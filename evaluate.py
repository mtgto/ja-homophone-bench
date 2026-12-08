"""予測を採点する。標準ライブラリだけで動く。

予測は1行が {"id": "ijidokun-323", "prediction": "納め"} のJSONL。prediction は answer と完全一致で比べる。

使い方:
    python evaluate.py data/ijidokun.jsonl predictions.jsonl
    python evaluate.py data/ijidokun.jsonl predictions.jsonl --skip-head     # 文頭の問題を除く (context を使わないとき)
    python evaluate.py data/ijidokun.jsonl predictions.jsonl --with-choices  # 選択肢のある問題だけ
"""

import argparse
import json
from collections import defaultdict


def evaluate(rows: list[dict], predictions: dict[str, str]) -> dict:
    """予測のない問題は外れとする。accuracy_macro は見出しごとの正解率の平均"""
    unknown = predictions.keys() - {row["id"] for row in rows}
    if unknown:
        raise ValueError(f"問題にないidの予測があります: {min(unknown)}")
    by_midashi = defaultdict(list)
    for row in rows:
        by_midashi[row["skk"]["midashi"]].append(predictions.get(row["id"]) == row["answer"])
    return {
        "questions": len(rows),
        "missing": len(rows) - len(predictions),
        "accuracy": sum(map(sum, by_midashi.values())) / len(rows),
        "accuracy_macro": sum(sum(c) / len(c) for c in by_midashi.values()) / len(by_midashi),
    }


def read_jsonl(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as file:
        return [json.loads(line) for line in file]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("questions")
    parser.add_argument("predictions")
    parser.add_argument("--skip-head", action="store_true", help="文頭の問題を除く")
    parser.add_argument("--with-choices", action="store_true", help="選択肢のある問題だけを採点する")
    args = parser.parse_args()
    all_rows = read_jsonl(args.questions)
    rows = [r for r in all_rows if (r["left"] or not args.skip_head) and (r["choices"] or not args.with_choices)]
    skipped = {r["id"] for r in all_rows} - {r["id"] for r in rows}
    predictions = {p["id"]: p["prediction"] for p in read_jsonl(args.predictions) if p["id"] not in skipped}
    print(json.dumps(evaluate(rows, predictions), indent=2))


if __name__ == "__main__":
    main()
