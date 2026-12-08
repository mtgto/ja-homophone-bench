# ライセンス

データとスクリプトで、ライセンスが異なります。

| 対象 | ライセンス |
|---|---|
| `data/` と `annotations/` のうち、名前が `ijidokun` で始まるファイル | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ja) |
| `data/` と `annotations/` のうち、名前が `wikipedia` で始まるファイル | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.ja) |
| それ以外のファイル（スクリプトなど） | [MIT](#mit-license) |

データのライセンスは、元になったデータのライセンスに合わせています。このリポジトリで加えた選択や加工について、追加の条件はありません。

*`ijidokun*` files are licensed under CC BY 4.0, `wikipedia*` files under CC BY-SA 4.0, and everything else under the MIT License.*

## データを取り込むとき

使うファイルに応じて、次の出典をREADMEやライセンス表記に書いてください。加工した場合は、そのことも書いてください。

`ijidokun.jsonl` を使う場合:

```
ijidokun.jsonl (https://github.com/mtgto/ja-homophone-bench) / CC BY 4.0
https://creativecommons.org/licenses/by/4.0/
「「異字同訓」の漢字の使い分け例」（文化審議会国語分科会、平成26年2月21日、文化庁）と、
so-5699氏による読みと文脈のデータ（https://github.com/azooKey/AzooKeyKanaKanjiConverter/issues/387）を加工して作成
```

`wikipedia.jsonl` または `wikipedia-train.jsonl` を使う場合:

```
wikipedia.jsonl, wikipedia-train.jsonl (https://github.com/mtgto/ja-homophone-bench) / CC BY-SA 4.0
https://creativecommons.org/licenses/by-sa/4.0/
日本語版Wikipediaの記事を加工して作成。元の記事は各行の title と revision を参照
```

- Wikipediaのファイルを配布するときは、各行の `title` と `revision` を残してください。元の記事と執筆者を示す情報になっています。
- Wikipediaのファイルを加工して配布するときは、加工後のデータもCC BY-SA 4.0にする必要があります。`ijidokun.jsonl` と混ぜて1つのデータに作り変える場合も同じです。
- 別々のファイルのまま取り込むなら、プロジェクトのほかの部分のライセンスを変える必要はありません。

## 出典

### ijidokun

- 用例は、「[「異字同訓」の漢字の使い分け例](https://www.bunka.go.jp/seisaku/bunkashingikai/kokugo/hokoku/pdf/ijidokun_140221.pdf)」（文化審議会国語分科会、平成26年2月21日、文化庁）によるものです。文化庁のサイトにも適用される[文部科学省ウェブサイト利用規約](https://www.mext.go.jp/b_menu/1351168.htm)は、CC BY 4.0と互換性があると定めています。
- 読みと直前の文（`context`）は、so-5699氏が [azooKey/AzooKeyKanaKanjiConverter#387](https://github.com/azooKey/AzooKeyKanaKanjiConverter/issues/387) でCC BY 4.0として公開したデータによるものです。直前の文は、so-5699氏がこのデータを作る際にAIで生成したもので、文化庁の資料には含まれていません。
- このリポジトリでは、文字の正規化（NFKC）、単語への分割、対象の語の選択、選択肢の追加、一部の読みの修正をしました。対象の語を選べない用例は除きました。

このデータは、国や文化庁が作成したものではありません。

### wikipedia

- 文章は、[日本語版Wikipedia](https://ja.wikipedia.org)の執筆者によるものです。元の記事は、`https://ja.wikipedia.org/w/index.php?oldid=<revision>` で見られます。執筆者は、記事の履歴で確認できます。
- このリポジトリでは、文の選択、脚注や書式の除去、文字の正規化（NFKC）、単語への分割、対象の語と読みと選択肢の追加をしました。

このデータは、ウィキメディア財団やWikipediaの執筆者が作成または推奨したものではありません。

### データの作成に使ったもの

次の辞書とソフトウェアは、このリポジトリには含まれていません。

- [SKK-JISYO.L](https://github.com/skk-dev/dict)（SKK Development Team、GPL-2.0-or-later）は、問題にする語を選ぶために使いました。使ったのは、2026年12月に[配布ページ](https://skk-dev.github.io/dict/)で公開されていた `SKK-JISYO.L.gz` です。
- SudachiPyとSudachiDict（Apache-2.0）は、単語の区切りと読みを推定するために使いました。

## MIT License

Copyright (c) 2026 mtgto

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
