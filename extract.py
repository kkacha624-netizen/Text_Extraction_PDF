"""横書きPDFをページ順にテキスト化するCLI。"""

import argparse
import sys
from pathlib import Path

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.utils import extract_text

from layout import gutter, header_end


def page_text(page, columns):
    middle = gutter(page, columns)
    if middle is None:
        return page.extract_text(x_tolerance=1)
    header, left, right = [], [], []
    boundary = header_end(page)
    for char in page.chars:
        if char["bottom"] < boundary:
            header.append(char)
            continue
        side = left if (char["x0"] + char["x1"]) / 2 < middle else right
        side.append(char)

    parts = [extract_text(side, x_tolerance=1).strip() for side in (left, right)]
    if columns == "auto" and any(len(part.splitlines()) < 2 for part in parts):
        return page.extract_text(x_tolerance=1)
    if header:
        parts.insert(0, extract_text(header, x_tolerance=1))
    return "\n\n".join(filter(None, parts))


def extract_pdf(path, columns):
    pages = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            try:
                pages.append(page_text(page, columns).strip())
            finally:
                page.close()
    if not any(pages):
        raise ValueError("抽出できる文字がありません。画像のみのPDFにはOCRが必要です。")
    return "\n\n".join(pages) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="入力PDF")
    parser.add_argument("-o", "--output", type=Path, help="保存先（省略時は標準出力）")
    parser.add_argument(
        "--columns",
        choices=["auto", "1", "2"],
        default="auto",
        help="段数（既定は自動判定）",
    )
    parser.add_argument(
        "--assets", type=Path, help="数式・画像・参考文献の保存先（新規フォルダー）"
    )
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--tex-source", type=Path, help="論文の .tex または .tar.gz")
    sources.add_argument("--arxiv", help="原式を取得するarXiv ID")
    parser.add_argument(
        "--math-ocr", action="store_true", help="原式がない場合に数式をOCRで認識"
    )
    parser.add_argument(
        "--ocr-engine",
        choices=["pix2tex", "paddle"],
        default="pix2tex",
        help="--math-ocr の認識モデル（paddle は PP-FormulaNet_plus-L）",
    )
    parser.add_argument("--ocr-device", choices=["cpu", "cuda", "auto"], default="auto")
    args = parser.parse_args(argv)
    if (args.tex_source or args.arxiv or args.math_ocr) and not args.assets:
        parser.error("LaTeXの抽出には --assets を指定してください")
    try:
        if args.assets:
            from assets import export_assets
            from latex_math import load_math

            blocks = None
            if args.tex_source or args.arxiv:
                try:
                    blocks = load_math(args.tex_source, args.arxiv)
                except (OSError, ValueError) as exc:
                    if not args.math_ocr:
                        raise
                    print(f"原式の取得失敗。OCRを使用します: {exc}", file=sys.stderr)
            export_assets(
                args.pdf,
                args.assets,
                args.columns,
                blocks,
                args.ocr_device if args.math_ocr else None,
                args.ocr_engine,
            )
            if not args.output:
                return
        text = extract_pdf(args.pdf, args.columns)
    except FileExistsError:
        parser.exit(1, f"保存先が既に存在します: {args.assets}\n")
    except PDFPasswordIncorrect:
        parser.exit(1, "パスワードで保護されたPDFは読み込めません。\n")
    except Exception as error:
        parser.exit(1, f"抽出に失敗しました ({args.pdf}): {error}\n")

    try:
        if args.output:
            with args.output.open("x", encoding="utf-8", newline="\n") as out:
                out.write(text)
        else:
            sys.stdout.reconfigure(encoding="utf-8", newline="\n")
            sys.stdout.write(text)
    except FileExistsError:
        parser.exit(1, f"保存先が既に存在します: {args.output}\n")
    except OSError as error:
        parser.exit(1, f"出力できません: {error}\n")


if __name__ == "__main__":
    main()
