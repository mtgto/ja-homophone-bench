"""python -m unittest discover tests"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from wikitext import Sentence, sentences  # noqa: E402


def texts(wikitext):
    return [s.text for s in sentences(wikitext)]


class WikitextTests(unittest.TestCase):
    def test_previous_sentence_in_same_paragraph(self):
        self.assertEqual(sentences("最初の文。次の文。\n\n別の段落。"),
                         [Sentence("", "最初の文。"), Sentence("最初の文。", "次の文。"), Sentence("", "別の段落。")])

    def test_links_and_emphasis(self):
        self.assertEqual(texts("'''本社'''は[[東京都|東京]]の[[渋谷区]]にある。"), ["本社は東京の渋谷区にある。"])

    def test_file_with_link_in_caption(self):
        self.assertEqual(texts("[[File:a.jpg|thumb|[[名古屋駅]]。]]駅を出た。"), ["駅を出た。"])

    def test_references_are_removed(self):
        self.assertEqual(texts('税を納めた<ref name="a" />。橋を渡る<ref>本<br />1頁。</ref>{{Sfn|佐藤|2001|p=3}}。<!-- 注。 -->'),
                         ["税を納めた。", "橋を渡る。"])

    def test_templates_with_text(self):
        self.assertEqual(texts("{{仮リンク|山田橋|en|Yamada|label=橋}}と{{lang|en|Abbey}}と{{読み仮名|生田|いくた}}を見た。"),
                         ["橋とAbbeyと生田を見た。"])

    def test_empty_label_uses_article_name(self):
        self.assertEqual(texts("{{仮リンク|山田橋|en|Yamada|label=}}を渡る。"), ["山田橋を渡る。"])

    def test_sentence_with_unknown_markup_is_dropped(self):
        # 中身の分からないテンプレートのある文は使わず、次の文の前の文にもしない
        self.assertEqual(sentences("長さは{{convert|3|m}}である。次の文。<math>x</math>を解く。"), [Sentence("", "次の文。")])

    def test_sentence_with_visible_citation_is_dropped(self):
        # 本文に著者名を出すものと、囲んだ本文に疑問を示すもの
        self.assertEqual(texts("{{Harvtxt|佐藤|2001}}による図。{{要出典範囲|橋は古い|date=2020年}}。{{読み仮名||転害門|てがいもん}}。本文{{要出典|date=2020年}}。"),
                         ["本文。"])

    def test_only_paragraphs(self):
        self.assertEqual(texts("== 歴史 ==\n* 箇条書き。\n{| class=\"a\"\n|-\n| 表の中。\n表の続き。\n|}\n{{Infobox\n|名前 = 箱。\n}}\n本文。"),
                         ["本文。"])

    def test_period_in_brackets_does_not_end_sentence(self):
        self.assertEqual(texts("彼は「行く。待て。」と言った。終わり。"), ["彼は「行く。待て。」と言った。", "終わり。"])

    def test_text_without_period_is_dropped(self):
        self.assertEqual(texts("見出しのような行\n本文。続き"), ["本文。"])


if __name__ == "__main__":
    unittest.main()
