"""Compare matching display blocks in two manifests after checking their order."""

import argparse
import json
import re
from pathlib import Path


def normalize(text):
    text = re.sub(
        r"\\(?:begin|end)\{(?:align\*?|equation\*?|array)\}(?:\{c\})?", "", text
    )
    text = re.sub(r"\\label\{[^}]*\}|\\[\[\]]", "", text)
    text = re.sub(r"\\(?:mathrm|operatorname\*?|text|left|right)\b\*?", "", text)
    text = re.sub(r"\\(max|min|sin|cos|tan|log|exp)\b", r"{\1}", text)
    text = re.sub(r"([_^])\{([0-9a-zA-Z])\}", r"\1\2", text)
    return re.sub(r"\s+", "", text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("prediction", type=Path)
    args = parser.parse_args()
    expected, actual = [
        json.loads(p.read_text(encoding="utf8"))["latex"]
        for p in (args.reference, args.prediction)
    ]
    if not expected or len(expected) != len(actual):
        parser.error("比較対象の数式数が異なるか空です")
    matches = [
        normalize(a["latex"]) == normalize(b["latex"])
        for a, b in zip(expected, actual, strict=True)
    ]
    print(
        json.dumps(
            dict(
                matches=matches,
                exact=sum(matches),
                total=len(matches),
                seconds=round(sum(b["seconds"] for b in actual), 3),
            )
        )
    )


if __name__ == "__main__":
    main()
