"""Wikipediaの記事の本文 (wikitext) から文を取り出す。段落の文だけを使い、箇条書き、表、脚注は使わない。"""

import html
import re
from dataclasses import dataclass

# 中身を文字列にできない記法の跡。これを含む文は使わない
UNKNOWN = "￼"
TEMPLATE = re.compile(r"\{\{((?:[^{}]|\{(?!\{)|\}(?!\}))*)\}\}")
TABLE = re.compile(r"^[ :]*\{\|(?:(?!^[ :]*\{\|)[\s\S])*?^[ ]*\|\}", re.M)
LINK = re.compile(r"\[\[([^\[\]]*)\]\]")
# 脚注や目印のように、本文に文字を出さないテンプレート。「要出典範囲」などは本文を囲むので含めない
SILENT = re.compile(r"(?!.*範囲)(sfn|efn|r$|rp$|refnest|要出典|要検証|要ページ番号|anchors?$|full|出典|信頼性|いつ|誰|どこ)", re.I)
OPENING, CLOSING = "「『（(", "」』）)"


@dataclass(frozen=True)
class Sentence:
    previous: str
    """同じ段落の直前の文。段落の最初の文と、直前の文を使えない文では空"""
    text: str


def expand_template(match: re.Match) -> str:
    name, *params = [p.strip() for p in match[1].split("|")]
    positional = [p for p in params if not re.match(r"[\w\-]+\s*=", p)]
    named = dict(p.split("=", 1) for p in params if re.match(r"[\w\-]+\s*=", p))
    lowered = name.lower()
    if lowered in ("仮リンク", "ill2", "日本語版にない記事リンク") and positional:
        return named.get("label", "").strip() or positional[0].strip()
    if lowered == "lang" and len(positional) >= 2:
        return positional[1] or UNKNOWN
    if lowered in ("読み仮名", "読み仮名_ruby不使用", "ruby", "nowrap", "nobr", "補助漢字フォント", "jis2004フォント") and positional:
        return positional[0] or UNKNOWN
    return "" if SILENT.match(name) else UNKNOWN


def expand_link(match: re.Match) -> str:
    target, *rest = match[1].split("|")
    if re.match(r"\s*(file|image|ファイル|画像|category|カテゴリ)\s*:", target, re.I):
        return ""
    return rest[-1] if rest else target.lstrip(":")


def replace_nested(pattern: re.Pattern, replacement, text: str) -> str:
    """内側から順に、なくなるまで置き換える"""
    while True:
        replaced = pattern.sub(replacement, text)
        if replaced == text:
            return text
        text = replaced


def plain_text(wikitext: str) -> str:
    text = re.sub(r"<!--[\s\S]*?-->", "", wikitext)
    text = re.sub(r"<ref\b[^<>]*/>", "", text, flags=re.I)
    text = re.sub(r"<ref\b[^<>]*>[\s\S]*?</ref\s*>", "", text, flags=re.I)
    text = re.sub(r"<(math|gallery|timeline|syntaxhighlight|score|poem|blockquote|table|div)\b[^>]*>[\s\S]*?</\1\s*>",
                  UNKNOWN, text, flags=re.I)
    text = replace_nested(TEMPLATE, expand_template, text)
    text = replace_nested(TABLE, "", text)
    text = replace_nested(LINK, expand_link, text)
    text = re.sub(r"\[https?://[^\s\]]+ ([^\]]*)\]", r"\1", text)
    text = re.sub(r"'{2,}", "", text)
    return html.unescape(text)


def split_sentences(paragraph: str) -> list[str]:
    """「。」で分ける。かっこの中の「。」では分けず、「。」で終わらない残りは捨てる"""
    result, start, depth = [], 0, 0
    for i, c in enumerate(paragraph):
        if c in OPENING:
            depth += 1
        elif c in CLOSING:
            depth = max(0, depth - 1)
        elif c == "。" and depth == 0:
            result.append(paragraph[start : i + 1].strip())
            start = i + 1
    return result


def is_usable(sentence: str) -> bool:
    return len(sentence) > 1 and not re.search(UNKNOWN + r"|\{\{|\}\}|\[\[|\]\]|[<>|]|https?:|__", sentence)


def sentences(wikitext: str) -> list[Sentence]:
    result = []
    for line in plain_text(wikitext).split("\n"):
        # 行頭の記号は箇条書き、字下げ、見出し、表。空白は整形済みの文
        if not line or line[0] in "*#:;=|!{} \t":
            continue
        previous = ""
        for sentence in split_sentences(line):
            usable = is_usable(sentence)
            if usable:
                result.append(Sentence(previous, sentence))
            previous = sentence if usable else ""
    return result
