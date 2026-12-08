"""文をSKKで入力するときの単語の列に分ける。

    税を納める。 → [{"s": "税", "y": "ぜい"}, {"s": "を"}, {"s": "納", "y": "おさm", "o": "め"}, {"s": "る"}, {"s": "。"}]

- y があるトークンは変換する語。s が正解の変換候補、y がSKK辞書の見出し、o が送り仮名の1文字目。
- y がないトークンはかなや記号のまま入力する文字列。
- 各トークンの s + o を順に並べると元の文になる。
"""

import re
from dataclasses import dataclass

from sudachipy import SplitMode

KANJI = re.compile(r"[㐀-䶿一-鿿豈-﫿々〆ヶ]")
KANJI_OR_HIRAGANA = re.compile(r"^[㐀-䶿一-鿿豈-﫿々〆ヶぁ-ゖー]+$")
HIRAGANA = re.compile(r"^[ぁ-ゖー]+$")
TRAILING_HIRAGANA = re.compile(r"[ぁ-ゖ]+$")
INFLECTING = {"動詞", "形容詞"}

# 送り仮名の1文字目から見出しの末尾につけるローマ字。SKK-JISYO.Lの慣習に合わせる (買っ → かt)。
OKURI_CONSONANT = {}
for consonant, kanas in {
    "a": "あ", "i": "い", "u": "う", "e": "え", "o": "お",
    "k": "かきくけこ", "g": "がぎぐげご", "s": "さしすせそ", "z": "ざずぜぞ", "j": "じ",
    "t": "たちつてとっ", "d": "だぢづでど", "n": "なにぬねのん", "h": "はひふへほ",
    "b": "ばびぶべぼ", "p": "ぱぴぷぺぽ", "m": "まみむめも", "y": "やゆよ",
    "r": "らりるれろ", "w": "わを",
}.items():
    for kana in kanas:
        OKURI_CONSONANT[kana] = consonant


def to_hiragana(katakana: str) -> str:
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in katakana)


@dataclass
class AnalyzedToken:
    token: dict
    pos: tuple[str, ...]
    """Sudachiの品詞。送り仮名を次の形態素から補った語では、漢字のある形態素のもの"""


def analyze(tokenizer, sentence: str, mode: SplitMode) -> list[AnalyzedToken]:
    analyzed: list[AnalyzedToken] = []
    # 送り仮名が次の語の先頭にある動詞・形容詞 (「来た」は「来」「た」に分かれる)。SKKでは KiTa と入力する
    waiting_okuri: dict | None = None
    for m in tokenizer.tokenize(sentence, mode):
        surface = m.surface()
        pos = tuple(m.part_of_speech())

        def add(token: dict) -> None:
            analyzed.append(AnalyzedToken(token, pos))

        if waiting_okuri is not None and HIRAGANA.match(surface):
            waiting_okuri["y"] += OKURI_CONSONANT[surface[0]]
            waiting_okuri["o"] = surface[0]
            if len(surface) > 1:
                add({"s": surface[1:]})
            waiting_okuri = None
            continue
        waiting_okuri = None
        reading = to_hiragana(m.reading_form())
        if not KANJI.search(surface) or not KANJI_OR_HIRAGANA.match(surface) or not HIRAGANA.match(reading):
            add({"s": surface})
            continue
        inflecting = pos[0] in INFLECTING
        trailing = TRAILING_HIRAGANA.search(surface)
        if inflecting and trailing:
            kana = trailing.group()
            if not reading.endswith(kana) or len(reading) == len(kana):
                add({"s": surface})
                continue
            add({"s": surface[: -len(kana)], "y": reading[: -len(kana)] + OKURI_CONSONANT[kana[0]], "o": kana[0]})
            if len(kana) > 1:
                add({"s": kana[1:]})
        else:
            token = {"s": surface, "y": reading}
            add(token)
            if inflecting:
                waiting_okuri = token
    return analyzed


def tokens_of(tokenizer, sentence: str, mode: SplitMode) -> list[dict]:
    return [a.token for a in analyze(tokenizer, sentence, mode)]
