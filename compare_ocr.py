"""Compare matching display blocks in two manifests after checking their order."""

import argparse
import json
import re
from pathlib import Path

from latex_math import DISPLAY_ENVS


def normalize(text):
    text = re.sub(
        rf"\\(?:begin|end)\{{(?:{DISPLAY_ENVS}|array|aligned)\*?\}}(?:\{{c\}})?",
        "",
        text,
    )
    text = re.sub(r"\\label\{[^}]*\}|\\[\[\]]|\$\$", "", text)
    text = re.sub(r"\\(?:mathrm|operatorname\*?|text|left|right)\b\*?", "", text)
    text = re.sub(r"\\(max|min|sin|cos|tan|log|exp)\b", r"{\1}", text)
    text = re.sub(r"([_^])\{([0-9a-zA-Z])\}", r"\1\2", text)
    return re.sub(r"\s+", "", re.sub(r"(?<!\\)&", "", text))


def similarity(left, right):
    """One minus normalized character-level Levenshtein distance."""
    previous = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        row = [i]
        for j, b in enumerate(right, 1):
            row.append(min(previous[j] + 1, row[-1] + 1, previous[j - 1] + (a != b)))
        previous = row
    return 1 - previous[-1] / max(len(left), len(right), 1)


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
    scores = [
        similarity(normalize(a["latex"]), normalize(b["latex"]))
        for a, b in zip(expected, actual, strict=True)
    ]
    matches = [s == 1 for s in scores]
    print(
        json.dumps(
            dict(
                matches=matches,
                exact=sum(matches),
                similarity=[round(s, 4) for s in scores],
                mean_similarity=round(sum(scores) / len(scores), 4),
                total=len(matches),
                seconds=round(sum(b["seconds"] for b in actual), 3),
            )
        )
    )


if __name__ == "__main__":
    main()
