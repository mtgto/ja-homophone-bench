#!/bin/sh
# data/ を作り直すための元データを work/src にダウンロードする。data/ を使うだけなら要らない。
# - 文化庁『「異字同訓」の漢字の使い分け例』の用例に読みと左文脈を付けたもの (CC BY 4.0)
# - 日本語版Wikipediaの「良質な記事」 (CC BY-SA 4.0)。約200MBあり、6分ほどかかる
# - SKK-JISYO.L (GPL-2.0-or-later)。問題にする語を選ぶために使い、data/ には含めない

set -eu
cd "$(dirname "$0")/.."
mkdir -p work/src
cd work/src

if [ ! -f ijidokun.jsonl ]; then
  curl -sSfL -o ijidokun.jsonl https://github.com/user-attachments/files/35764415/ijidokun_zenz_format.jsonl.txt
fi
# annotations/ijidokun-targets.tsv が行番号で用例を指すので、内容が変わっていたら使わない
echo "dde064adb00082df05d3bcf4dbca184aa7a741df79a9fd78f308c17daf42395f  ijidokun.jsonl" | shasum -a 256 -c -
if [ ! -f SKK-JISYO.L ]; then
  curl -sSfL -o SKK-JISYO.L.gz https://skk-dev.github.io/dict/SKK-JISYO.L.gz
  gunzip SKK-JISYO.L.gz
fi
# 公開している data/ を作ったときのファイル。更新されていると data/ の内容も変わる
shasum -a 256 -c - <<'SUMS' || echo "公開している data/ を作ったときと元データが違います" >&2
d3ff9ed7f6b614cda8fff11faedb509fe8ce9892e8412eb04f1e0883743327ff  SKK-JISYO.L
SUMS
cd ../..
python3 -I scripts/fetch_wikipedia.py
