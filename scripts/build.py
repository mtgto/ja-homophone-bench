"""data/ のJSONLを作る。形式は README.md を参照。

使い方 (先に scripts/fetch.sh で work/src に元データを取得する):
    python scripts/build.py               annotations/wikipedia-review.tsv の点検結果に従って作る
    python scripts/build.py --candidates  点検する候補を work/candidates.jsonl に書き出す
"""

import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from sudachipy import Dictionary, SplitMode

ROOT = Path(__file__).resolve().parent.parent
# python -I ではスクリプトのディレクトリから import できない
sys.path.insert(0, str(ROOT / "scripts"))

from skk_tokens import analyze, tokens_of  # noqa: E402
from wikitext import sentences as sentences_of  # noqa: E402

SRC = ROOT / "work/src"
DATA = ROOT / "data"
ANNOTATIONS = ROOT / "annotations"
# 表記ごとの、点検する候補、問題、学習用の文の数。点検で落ちる分だけ、候補を問題より多くする
CANDIDATES = 6
QUESTIONS = 5
TRAINING = 10
# 使う文の長さ
LENGTH = range(15, 81)

Form = tuple[str, str, str]
"""見出し、表記、送り仮名"""


def load_skk_dict(path: Path) -> dict[str, list[str]]:
    """見出しから変換候補の表記への対応。注釈と送りブロックは除く"""
    entries = {}
    for line in path.read_bytes().decode("euc_jis_2004", errors="replace").splitlines():
        if line.startswith(";") or " /" not in line:
            continue
        midashi, candidates = line.split(" /", 1)
        candidates = re.sub(r"\[[^\]]*\]/", "", candidates)
        entries[midashi] = [c.split(";")[0] for c in candidates.split("/") if c]
    return entries


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def sentence_tokens(tokenizer, sentence: str) -> list[dict]:
    return tokens_of(tokenizer, unicodedata.normalize("NFKC", sentence), SplitMode.A)


def text_of(tokens: list[dict]) -> str:
    return "".join(t["s"] + t.get("o", "") for t in tokens)


def question_fields(context: list[dict], tokens: list[dict], index: int) -> dict:
    """tokens[index] を対象とする問題の、問題集に共通の項目"""
    target = tokens[index]
    okuri = target.get("o", "")
    return {
        "context": text_of(context),
        "left": text_of(tokens[:index]),
        "reading": re.sub(r"[a-z]$", "", target["y"]) + okuri,
        "answer": target["s"] + okuri,
        "choices": [],
        "right": text_of(tokens[index + 1 :]),
        "skk": {"midashi": target["y"], "word": target["s"], "okuri": okuri, "context": context, "left": tokens[:index]},
    }


GODAN = ["かきくけこ", "がぎぐげご", "さしすせそ", "たちつてと", "なにぬねの", "ばびぶべぼ", "まみむめも", "らりるれろ"]


def complete_forms(forms: set[Form]) -> set[Form]:
    """実際の文にたまたま出なかった五段活用の形を補う。
    「躍り」と「躍る」のようにイ段とウ段の両方があれば五段活用とみなす。一段活用には片方しかない (借り、着る)"""
    result = set(forms)
    for midashi, word, okuri in forms:
        for row in GODAN:
            if okuri == row[1] and (midashi, word, row[2]) in forms:
                result |= {(midashi, word, kana) for kana in row}
    return result


def conjugated_choices(midashi: str, word: str, okuri: str, group: list[str], forms: set[Form]) -> list[str]:
    """groupの表記に送り仮名を付けた選択肢。正解のほかになければ空にする。
    SKKの見出しは送り仮名の子音までなので、「吸っ」に対する「捨っ」のような、formsにない形を除く"""
    words = [w for w in sorted(group) if w == word or (midashi, w, okuri) in forms]
    return [w + okuri for w in words] if len(words) >= 2 else []


def add_choices(rows: list[dict], groups: dict[str, list[str]], forms: set[Form]) -> None:
    for row in rows:
        skk = row["skk"]
        row["choices"] = conjugated_choices(skk["midashi"], skk["word"], skk["okuri"], groups[skk["midashi"]], forms)


# 異字同訓


def ijidokun_rows(tokenizer, items: list[dict], targets: list[tuple[int, str, str]]) -> list[dict]:
    """targets は (1始まりの行番号, 見出し, 正解)。見出しはSudachiの推定より優先する"""
    rows = []
    for line, midashi, word in targets:
        item = items[line - 1]
        tokens = sentence_tokens(tokenizer, item["output"])
        indices = [i for i, t in enumerate(tokens) if "y" in t and t["s"] == word]
        if not indices:
            raise ValueError(f"{line}行目の用例に対象の {word} がありません: {item['output']}")
        index = next((i for i in indices if tokens[i]["y"] == midashi), indices[0])
        tokens[index]["y"] = midashi
        context = sentence_tokens(tokenizer, item["left_context"])
        rows.append({"id": f"ijidokun-{line}", **question_fields(context, tokens, index), "line": line})
    return rows


def build_ijidokun(tokenizer, forms: set[Form]) -> None:
    items = [json.loads(line) for line in open(SRC / "ijidokun.jsonl", encoding="utf-8")]
    targets = []
    for row in open(ANNOTATIONS / "ijidokun-targets.tsv", encoding="utf-8"):
        line, midashi, word = row.rstrip("\n").split("\t")
        targets.append((int(line), midashi, word))
    rows = ijidokun_rows(tokenizer, items, targets)
    answers = {(r["skk"]["midashi"], r["skk"]["word"], r["skk"]["okuri"]) for r in rows}
    groups = defaultdict(set)
    for midashi, word, _ in answers:
        groups[midashi].add(word)
    add_choices(rows, groups, complete_forms(forms | answers))
    write_jsonl(DATA / "ijidokun.jsonl", rows)
    print(f"ijidokun: {len(rows)}問 (文頭 {sum(not r['left'] for r in rows)}、選択肢なし {sum(not r['choices'] for r in rows)})")


# Wikipedia


@dataclass(frozen=True)
class Occurrence:
    """文の中で対象になる語が出てくる箇所"""

    revision: int
    """記事の版番号"""
    sentence: int
    """記事の中で何番目の文か"""
    text: str
    previous: str
    """同じ段落の直前の文"""
    tokens: list[dict]
    index: int
    """tokensの中の対象の位置"""

    @property
    def id(self) -> str:
        return f"wikipedia-{self.revision}-{self.sentence}-{self.index}"


def digest(value: object) -> bytes:
    return hashlib.sha256(str(value).encode()).digest()


def side_of(revision: int) -> str:
    """記事ごとに学習用 (train) と評価用 (eval) に分ける"""
    return "train" if digest(revision)[0] % 2 == 0 else "eval"


def is_near_duplicate(a: str, b: str) -> bool:
    """文字bigramの集合のJaccard係数が0.5以上か"""
    bigrams_a, bigrams_b = ({s[i : i + 2] for i in range(len(s) - 1)} for s in (a, b))
    union = bigrams_a | bigrams_b
    return not union or len(bigrams_a & bigrams_b) / len(union) >= 0.5


def pick(occurrences: list[Occurrence], count: int) -> list[Occurrence]:
    """最大count個を選ぶ。同じ記事からは1つだけにし、ほぼ同じ文も1つだけにする"""
    picked: list[Occurrence] = []
    for occurrence in sorted(occurrences, key=lambda o: digest(o.id)):
        if len(picked) == count:
            break
        if not any(occurrence.revision == o.revision or is_near_duplicate(occurrence.text, o.text) for o in picked):
            picked.append(occurrence)
    return picked


def reviewed(candidates: list[Occurrence], verdicts: dict[str, str], count: int) -> list[Occurrence]:
    """点検で ok になった候補の先頭からcount個"""
    missing = [o.id for o in candidates if o.id not in verdicts]
    if missing:
        raise ValueError(f"点検していない候補が{len(missing)}個あります: {missing[0]}")
    return [o for o in candidates if verdicts[o.id] == "ok"][:count]


def selectable(questions: dict[tuple[str, str], list[Occurrence]]) -> dict[tuple[str, str], list[Occurrence]]:
    """正解になる表記が2つ以上ある見出しの問題だけにする"""
    words = Counter(midashi for (midashi, _), os in questions.items() if os)
    return {(midashi, word): os for (midashi, word), os in questions.items() if os and words[midashi] >= 2}


def is_affix_or_number(pos: tuple[str, ...]) -> bool:
    return pos[0] in ("接頭辞", "接尾辞") or pos[:2] == ("名詞", "数詞")


def spans(tokens: list[dict]) -> list[tuple[int, int]]:
    """各トークンの文中での範囲。送り仮名を含む"""
    result, start = [], 0
    for token in tokens:
        end = start + len(token["s"] + token.get("o", ""))
        result.append((start, end))
        start = end
    return result


def words_in_dict(tokenizer, text: str, skk_dict: dict[str, list[str]]) -> list[tuple[int, int]]:
    """最も長い単位で分けたとき、SKK辞書に1語で載っている語の範囲"""
    tokens = tokens_of(tokenizer, text, SplitMode.C)
    return [span for token, span in zip(tokens, spans(tokens)) if token["s"] in skk_dict.get(token.get("y"), [])]


def starts_midway(tokenizer, text: str) -> bool:
    """引用や数式の行に続く段落のように、文の途中から始まるか"""
    morphemes = tokenizer.tokenize(text, SplitMode.C)
    return len(morphemes) > 0 and (morphemes[0].part_of_speech()[0] in ("助詞", "助動詞") or text[0] in "、。")


def collect_occurrences(
    tokenizer, sentences: Iterable[tuple[int, int, str, str]], skk_dict: dict[str, list[str]]
) -> dict[tuple[str, str], list[Occurrence]]:
    """対象になれる語を (見出し, 表記) ごとに集める。sentences は (版番号, 文の番号, 直前の文, 本文)"""
    found = defaultdict(list)
    for revision, sentence, previous, text in sentences:
        try:
            analyzed = analyze(tokenizer, text, SplitMode.A)
            words = words_in_dict(tokenizer, text, skk_dict)
        except KeyError:
            # 送り仮名が小書きの仮名や長音で始まる文。SKKの見出しにできない
            continue
        tokens = [a.token for a in analyzed]
        has_previous = False
        for index, (a, (start, end)) in enumerate(zip(analyzed, spans(tokens))):
            midashi, word = a.token.get("y"), a.token["s"]
            if midashi is None:
                continue
            # 「日曜日」の「日」のように1語で引ける語の一部は、選び分けではなく区切りの問題になる
            is_part = any(s <= start and end <= e and (s, e) != (start, end) for s, e in words)
            if has_previous and not is_part and not is_affix_or_number(a.pos) and word in skk_dict.get(midashi, []):
                found[midashi, word].append(Occurrence(revision, sentence, text, previous, tokens, index))
            has_previous = True
    return dict(found)


def load_pages() -> dict[int, dict]:
    return {page["revision"]: page for page in map(json.loads, open(SRC / "wikipedia.jsonl", encoding="utf-8"))}


def wikipedia_sentences(tokenizer, pages: dict[int, dict]) -> Iterable[tuple[int, int, str, str]]:
    for revision, page in pages.items():
        for number, sentence in enumerate(sentences_of(page["wikitext"])):
            text = unicodedata.normalize("NFKC", sentence.text)
            if len(text) in LENGTH and not starts_midway(tokenizer, text):
                previous = unicodedata.normalize("NFKC", sentence.previous)
                yield revision, number, "" if starts_midway(tokenizer, previous) else previous, text


def load_groups() -> dict[str, list[str]]:
    rows = (line.rstrip("\n").split("\t") for line in open(ANNOTATIONS / "wikipedia-groups.tsv", encoding="utf-8"))
    return {midashi: words.split(" ") for midashi, words in rows}


def load_verdicts() -> dict[str, str]:
    return dict(line.rstrip("\n").split("\t") for line in open(ANNOTATIONS / "wikipedia-review.tsv", encoding="utf-8"))


def question_row(tokenizer, occurrence: Occurrence, page: dict) -> dict:
    try:
        context = sentence_tokens(tokenizer, occurrence.previous)
    except KeyError:
        context = []
    return {"id": occurrence.id, **question_fields(context, occurrence.tokens, occurrence.index),
            "revision": occurrence.revision, "title": page["title"]}


def build_wikipedia(tokenizer, pages: dict[int, dict], found: dict[tuple[str, str], list[Occurrence]],
                    forms: set[Form], only_candidates: bool) -> None:
    groups = load_groups()
    candidates, training = {}, {}
    for midashi, words in groups.items():
        for word in words:
            # 組のほかの表記がその活用形を取らない箇所は、選び分けにならない
            occurrences = [o for o in found[midashi, word]
                           if conjugated_choices(midashi, word, o.tokens[o.index].get("o", ""), words, forms)]
            candidates[midashi, word] = pick([o for o in occurrences if side_of(o.revision) == "eval"], CANDIDATES)
            training[midashi, word] = pick([o for o in occurrences if side_of(o.revision) == "train"], TRAINING)

    if only_candidates:
        chosen = [o for os in candidates.values() for o in os]
    else:
        verdicts = load_verdicts()
        questions = selectable({key: reviewed(os, verdicts, QUESTIONS) for key, os in candidates.items()})
        chosen = [o for os in questions.values() for o in os]
        chosen.sort(key=lambda o: digest(o.id))
    rows = [question_row(tokenizer, o, pages[o.revision]) for o in chosen]
    add_choices(rows, groups, forms)
    if only_candidates:
        write_jsonl(ROOT / "work/candidates.jsonl", rows)
        print(f"候補: {len(rows)}問")
        return
    write_jsonl(DATA / "wikipedia.jsonl", rows)
    used = {midashi for midashi, _ in questions}
    unique = {(o.revision, o.sentence): o for (midashi, _), os in training.items() if midashi in used for o in os}
    write_jsonl(DATA / "wikipedia-train.jsonl",
                [{"id": f"wikipedia-{o.revision}-{o.sentence}", "text": o.text, "skk": {"tokens": o.tokens},
                  "revision": o.revision, "title": pages[o.revision]["title"]}
                 for o in sorted(unique.values(), key=lambda o: digest(f"{o.revision}-{o.sentence}"))])
    print(f"wikipedia: 見出し {len({r['skk']['midashi'] for r in rows})}、{len(rows)}問、学習用の文 {len(unique)}")


def main() -> None:
    tokenizer = Dictionary().tokenizer()
    pages = load_pages()
    found = collect_occurrences(tokenizer, wikipedia_sentences(tokenizer, pages), load_skk_dict(SRC / "SKK-JISYO.L"))
    forms = complete_forms(
        {(midashi, word, o.tokens[o.index].get("o", "")) for (midashi, word), os in found.items() for o in os})
    only_candidates = sys.argv[1:] == ["--candidates"]
    if not only_candidates:
        build_ijidokun(tokenizer, forms)
    build_wikipedia(tokenizer, pages, found, forms, only_candidates)


if __name__ == "__main__":
    main()
