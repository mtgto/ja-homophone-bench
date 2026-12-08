"""日本語版Wikipediaの「良質な記事」の本文 (wikitext) を work/src/wikipedia.jsonl に取得する。

annotations/wikipedia-revisions.tsv (版番号と記事名) にある版を取得するので、記事が編集されても同じ本文になる。
`--list` を付けると、今の「良質な記事」の最新の版で一覧を作り直す。
"""

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REVISIONS = ROOT / "annotations/wikipedia-revisions.tsv"
OUTPUT = ROOT / "work/src/wikipedia.jsonl"
API = "https://ja.wikipedia.org/w/api.php"
# 1回で取得できる記事の上限
BATCH = 50
# APIの回数制限を避けるための間隔 (秒)
INTERVAL = 6


def query(**params: str) -> dict:
    command = ["curl", "-sSfG", "--compressed", "--retry", "5", "--retry-all-errors", "-A", "ja-homophone-bench/0.1", API]
    for key, value in {"action": "query", "format": "json", "formatversion": "2", **params}.items():
        command += ["--data-urlencode", f"{key}={value}"]
    result = json.loads(subprocess.run(command, capture_output=True, check=True).stdout)
    if "error" in result:
        raise RuntimeError(result["error"])
    time.sleep(INTERVAL)
    return result


def list_revisions() -> list[tuple[int, str]]:
    revisions, position = [], {}
    while True:
        result = query(generator="categorymembers", gcmtitle="Category:良質な記事", gcmnamespace="0", gcmlimit=str(BATCH),
                       prop="revisions", rvprop="ids", **position)
        revisions += [(page["revisions"][0]["revid"], page["title"]) for page in result["query"]["pages"]]
        if "continue" not in result:
            return sorted(revisions)
        position = result["continue"]


def main() -> None:
    if sys.argv[1:] == ["--list"]:
        REVISIONS.write_text("".join(f"{id}\t{title}\n" for id, title in list_revisions()), encoding="utf-8")
    revisions = [int(line.split("\t")[0]) for line in open(REVISIONS, encoding="utf-8")]
    # 途中で止まったときは、保存してある記事の続きから取得する
    saved = {json.loads(line)["revision"] for line in open(OUTPUT, encoding="utf-8")} if OUTPUT.exists() else set()
    rest = [revision for revision in revisions if revision not in saved]
    with open(OUTPUT, "a", encoding="utf-8") as output:
        for start in range(0, len(rest), BATCH):
            batch = rest[start : start + BATCH]
            result = query(revids="|".join(map(str, batch)), prop="revisions", rvprop="ids|content", rvslots="main")
            pages = {page["revisions"][0]["revid"]: page for page in result["query"]["pages"] if "revisions" in page}
            if set(pages) != set(batch):
                raise RuntimeError(f"取得できない版があります: {sorted(set(batch) - set(pages))}")
            for revision in batch:
                page = pages[revision]
                row = {"revision": revision, "title": page["title"], "wikitext": page["revisions"][0]["slots"]["main"]["content"]}
                output.write(json.dumps(row, ensure_ascii=False) + "\n")
            output.flush()
            print(f"{len(saved) + start + len(batch)}/{len(revisions)}", file=sys.stderr)


if __name__ == "__main__":
    main()
