"""python -m unittest discover tests"""

import sys
import tempfile
import unittest
from pathlib import Path

from sudachipy import Dictionary, SplitMode

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from build import (  # noqa: E402
    Occurrence,
    collect_occurrences,
    complete_forms,
    conjugated_choices,
    ijidokun_rows,
    is_near_duplicate,
    load_skk_dict,
    pick,
    reviewed,
    selectable,
    side_of,
    starts_midway,
)
from evaluate import evaluate  # noqa: E402
from skk_tokens import tokens_of  # noqa: E402

TOKENIZER = Dictionary().tokenizer()


class SkkTokensTests(unittest.TestCase):
    def test_split_mode(self):
        target = {"s": "合", "y": "あu", "o": "う"}
        self.assertIn(target, tokens_of(TOKENIZER, "会議で話し合う。", SplitMode.A))
        self.assertNotIn(target, tokens_of(TOKENIZER, "会議で話し合う。", SplitMode.C))

    def test_okuri_in_next_morpheme(self):
        self.assertIn({"s": "来", "y": "きt", "o": "た"}, tokens_of(TOKENIZER, "春が来た。", SplitMode.A))


class SkkDictTests(unittest.TestCase):
    def test_load(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dict"
            path.write_bytes(";; comment\nやすi /安/易;(easy) 見易い画面/\nおおk /大/多/[く/多/]/\n".encode("euc_jis_2004"))
            self.assertEqual(load_skk_dict(path), {"やすi": ["安", "易"], "おおk": ["大", "多"]})


ITEMS = [
    {"input": "ゼイヲオサメル。", "output": "税を納める。", "left_context": "支払いを済ませた。"},
    {"input": "アシノウラ。", "output": "足の裏。", "left_context": "砂浜を歩いた。"},
    {"input": "マクガヒラク。", "output": "幕が開く。", "left_context": "客席が静まった。"},
]


class IjidokunTests(unittest.TestCase):
    def test_row(self):
        row = ijidokun_rows(TOKENIZER, ITEMS, [(1, "おさm", "納")])[0]
        self.assertEqual({k: row[k] for k in ("id", "context", "left", "reading", "answer", "right", "line")},
                         {"id": "ijidokun-1", "context": "支払いを済ませた。", "left": "税を", "reading": "おさめ",
                          "answer": "納め", "right": "る。", "line": 1})
        self.assertEqual(row["skk"]["left"], [{"s": "税", "y": "ぜい"}, {"s": "を"}])
        self.assertEqual({k: row["skk"][k] for k in ("midashi", "word", "okuri")},
                         {"midashi": "おさm", "word": "納", "okuri": "め"})

    def test_head_without_okuri(self):
        row = ijidokun_rows(TOKENIZER, ITEMS, [(2, "あし", "足")])[0]
        self.assertEqual((row["left"], row["reading"], row["answer"], row["right"], row["skk"]["okuri"]),
                         ("", "あし", "足", "の裏。", ""))

    def test_annotated_reading_overrides_sudachi(self):
        row = ijidokun_rows(TOKENIZER, ITEMS, [(3, "あk", "開")])[0]
        self.assertEqual((row["reading"], row["answer"]), ("あく", "開く"))

    def test_target_not_in_sentence(self):
        with self.assertRaisesRegex(ValueError, "2行目"):
            ijidokun_rows(TOKENIZER, ITEMS, [(2, "あし", "脚")])


class ChoicesTests(unittest.TestCase):
    FORMS = {("おさm", "納", "め"), ("おさm", "収", "め"), ("おさm", "収", "ま"), ("すt", "捨", "て"), ("すt", "吸", "っ")}

    def test_fixed_order(self):
        self.assertEqual(conjugated_choices("おさm", "納", "め", ["納", "収"], self.FORMS), ["収め", "納め"])

    def test_forms_not_in_real_sentences_are_not_choices(self):
        # 「捨っ」は日本語にない。残りが正解だけなら選択肢はない
        self.assertEqual(conjugated_choices("すt", "吸", "っ", ["吸", "捨"], self.FORMS), [])

    def test_answer_is_always_a_choice(self):
        self.assertEqual(conjugated_choices("おさm", "治", "め", ["治", "収"], self.FORMS), ["収め", "治め"])


class CompleteFormsTests(unittest.TestCase):
    def added(self, midashi, word, okuri):
        return {o for _, _, o in complete_forms({(midashi, word, o) for o in okuri})} - set(okuri)

    def test_godan(self):
        self.assertEqual(self.added("おどr", "躍", "りる"), {"ら", "れ", "ろ"})

    def test_ichidan(self):
        # 「借る」「着り」「当つ」とは言わない
        self.assertEqual(self.added("かr", "借", "り"), set())
        self.assertEqual(self.added("きr", "着", "るれ"), set())
        self.assertEqual(self.added("あt", "当", "て"), set())


class WikipediaTests(unittest.TestCase):
    def occurrence(self, i, revision=None, text=None):
        # 既定の文は、互いに共通の文字bigramを持たない
        return Occurrence(i if revision is None else revision, i, text or chr(0x4E00 + 2 * i) + chr(0x4E01 + 2 * i), "", [], 0)

    def test_side_of_is_stable(self):
        # SHA-256の先頭1バイトは "1" が0x6b、"2" が0xd4
        self.assertEqual((side_of(1), side_of(2)), ("eval", "train"))

    def test_near_duplicate(self):
        self.assertTrue(is_near_duplicate("彼は新しい車を買った。", "彼は新しい家を買った。"))
        self.assertFalse(is_near_duplicate("彼は新しい車を買った。", "母が市場で魚を買った。"))

    def test_pick_does_not_depend_on_order(self):
        occurrences = [self.occurrence(i) for i in range(30)]
        picked = pick(occurrences, 10)
        self.assertEqual(len(picked), 10)
        self.assertEqual(picked, pick(occurrences[::-1], 10))

    def test_pick_uses_an_article_once(self):
        self.assertEqual(len(pick([self.occurrence(i, revision=1) for i in range(5)], 3)), 1)

    def test_pick_rejects_near_duplicates(self):
        self.assertEqual(len(pick([self.occurrence(i, text="彼は新しい車を買った。") for i in range(5)], 3)), 1)

    def test_collect_occurrences(self):
        # 「雨」は前に変換した語がないので対象にしない。「十」は数詞、「歳」は接尾辞。「傘」は辞書にない
        skk_dict = {"じゅう": ["十"], "さい": ["歳"], "あめ": ["雨"], "ふr": ["振", "降"]}
        sentences = [(1, 0, "", "雨が降る。"), (2, 5, "前の文。", "傘と十歳の子。")]
        found = collect_occurrences(TOKENIZER, sentences, skk_dict)
        self.assertEqual({key: [(o.revision, o.sentence, o.index) for o in os] for key, os in found.items()},
                         {("ふr", "降"): [(1, 0, 2)]})

    def test_collect_occurrences_skips_part_of_word_in_dict(self):
        # 「小麦粉」は1語で引けるので「粉」を対象にしない。1語で引けなければ対象にする
        skk_dict = {"こ": ["子", "粉"], "こむぎこ": ["小麦粉"]}
        sentences = [(1, 0, "", "店で小麦粉を買う。")]
        self.assertEqual(collect_occurrences(TOKENIZER, sentences, skk_dict), {})
        del skk_dict["こむぎこ"]
        self.assertEqual(list(collect_occurrences(TOKENIZER, sentences, skk_dict)), [("こ", "粉")])

    def test_starts_midway(self):
        # 引用や数式の行に続く段落は、文の途中から始まる
        for text in ("を失った植民地と交換する、というものであった。", "、レーズンパンを作る。", "とし、理念を述べた。"):
            self.assertTrue(starts_midway(TOKENIZER, text), text)
        for text in ("ところが、橋は落ちた。", "のちに橋を渡った。", "「のりたま」が発売された。", ""):
            self.assertFalse(starts_midway(TOKENIZER, text), text)

    def test_reviewed_keeps_only_ok(self):
        occurrences = [self.occurrence(i) for i in range(4)]
        verdicts = {o.id: v for o, v in zip(occurrences, ["ok", "曖昧", "ok", "ok"])}
        self.assertEqual(reviewed(occurrences, verdicts, 2), [occurrences[0], occurrences[2]])

    def test_reviewed_requires_verdict(self):
        with self.assertRaisesRegex(ValueError, "wikipedia-0-0-0"):
            reviewed([self.occurrence(0)], {}, 2)

    def test_selectable_requires_two_words(self):
        # 正解になる表記が1つしかない見出しは、いつも同じ表記を選べば解ける
        a, b, c = (self.occurrence(i) for i in range(3))
        self.assertEqual(selectable({("みr", "見"): [a], ("みr", "観"): [], ("よm", "読"): [b], ("よm", "詠"): [c]}),
                         {("よm", "読"): [b], ("よm", "詠"): [c]})


class EvaluateTests(unittest.TestCase):
    # 見出し a が3問、b が1問。4は文頭で、選択肢がない
    ROWS = [{"id": str(i), "left": "" if i == 3 else "左", "answer": "正", "choices": [] if i == 3 else ["正", "誤"],
             "skk": {"midashi": "aaab"[i]}} for i in range(4)]

    def test_missing_prediction_is_wrong(self):
        result = evaluate(self.ROWS, {"0": "正", "1": "正", "3": "誤"})
        self.assertEqual(result, {"questions": 4, "missing": 1, "accuracy": 0.5, "accuracy_macro": 1 / 3})

    def test_unknown_id(self):
        with self.assertRaisesRegex(ValueError, "x"):
            evaluate(self.ROWS, {"x": "正"})


if __name__ == "__main__":
    unittest.main()
