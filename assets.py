"""Extract paper assets in PDF coordinates (points from the top left)."""

import json
import re
from pathlib import Path

import pdfplumber
from PIL import ImageChops

from layout import gutter, header_end

HEADING = re.compile(r"(?:references|bibliography|参考文献)\s*[:：]?", re.I)
ENTRY = re.compile(r"^\s*(?:\[(\d+)\]|(\d{1,3})[.)](?=\s+\S))\s*")
CAPTION = re.compile(r"^(?:figure|fig\.?|図)\s*\d+\s*[:.：]", re.I)


def bibliography(pages):
    active = False
    entries = []
    numbered = None
    for page, lines in pages:
        # The visualization appendix can place a diagram label above its heading.
        if active and any(
            line["text"].strip() == "Attention Visualizations" for line in lines[:2]
        ):
            break
        for line in lines:
            text = line["text"].strip()
            if HEADING.fullmatch(text):
                active = True
                continue
            if not active or text.isdigit():
                continue
            if re.match(
                r"^(?:[Aa]ppendix\b|[A-Z]\.\s+(?:[A-Z][a-z]+\s+){1,5}[A-Z][a-z]+$|supplementary material|付録|Attention Visualizations$)",
                text,
            ):
                return entries
            match = ENTRY.match(text)
            if numbered is None:
                numbered = bool(match)
            if not numbered:
                if not entries or line["x0"] <= line["margin"] + 2:
                    entries.append(dict(number=len(entries) + 1, page=page, text=text))
                else:
                    entries[-1]["text"] += " " + text
            elif match:
                entries.append(
                    dict(
                        number=int(match[1] or match[2]),
                        page=page,
                        text=text[match.end() :],
                    )
                )
            elif entries:
                entries[-1]["text"] += " " + text
    return entries


def equations(page, lines, start, width):
    # Merge adjacent display lines, including detached indices and fractions.
    groups = []
    for line in sorted(lines, key=lambda item: item["top"]):
        if groups and line["top"] <= groups[-1][1] + 4.5:
            groups[-1][1] = max(groups[-1][1], line["bottom"])
            groups[-1][2].append(line)
        else:
            groups.append([line["top"], line["bottom"], [line]])
    for top, bottom, group in groups:
        if (
            group[0]["text"].startswith(("Table ", "Figure "))
            or bottom - top > 110
            or min(item["x0"] for item in group) < start + width * 0.21
        ):
            continue
        if not any(
            len(item["text"]) >= 5
            and not re.match(r"(?:Table |Input\s*=|Label\s*=)", item["text"])
            and item["x0"] > start + width * 0.23
            and re.search(r"[=≈≡≤≥∑∫]|\(\d+\)$", item["text"])
            for item in group
        ):
            continue
        yield (
            (
                min(item["x0"] for item in group),
                top,
                max(item["x1"] for item in group),
                bottom,
            ),
            ("\n".join(item["text"] for item in group)),
        )


def regions(page, sections, split):
    for obj in page.images:
        yield "images", (obj["x0"], obj["top"], obj["x1"], obj["bottom"]), ""
    for start, end, section in sections:
        for box, text in equations(page, section, start, end - start):
            yield "equations", box, text
        previous = header_end(page) if split else 0
        for line in sorted(section, key=lambda item: item["top"]):
            if CAPTION.match(line["text"]):
                wide = (
                    split
                    and start == 0
                    and line["x1"] >= split - 7
                    and any(
                        abs(c["top"] - line["top"]) < 3 and abs(c["x0"] - split) < 6
                        for c in page.chars
                    )
                )
                right = page.width if wide else end
                if line["top"] - previous > 30:
                    yield (
                        "figures",
                        (start, previous, right, line["top"] - 5),
                        line["text"],
                    )
            if (
                (
                    len(line["text"]) > (32 if split else 45)
                    and line["bottom"] - line["top"] >= 8.6
                    and len(re.findall(r"[a-zA-Z]{3,}", line["text"])) >= 4
                    and not re.search(r"(?:\b[a-z] ){3}", line["text"])
                )
                or CAPTION.match(line["text"])
                or (
                    previous
                    and line["top"] - previous < 8
                    and line["text"].endswith(".")
                )
            ):
                previous = line["bottom"] + 5


def export_assets(
    source: Path,
    folder: Path,
    columns,
    blocks=None,
    ocr_device=None,
    ocr_engine="pix2tex",
):
    folder.mkdir()
    records = {kind: [] for kind in ("images", "figures", "equations")}
    pages = []
    with pdfplumber.open(source) as pdf:
        for page in pdf.pages:
            split = gutter(page, columns)
            sections = []
            ordered = []
            for a, b in (
                [(0, split), (split, page.width)] if split else [(0, page.width)]
            ):
                region = (
                    page.crop((a, 0, b, page.height), strict=False) if split else page
                )
                lines = region.extract_text_lines(x_tolerance=1, return_chars=False)
                margin = min(
                    (line["x0"] for line in lines if len(line["text"]) > 15), default=a
                )
                for line in lines:
                    line["margin"] = margin
                sections.append((a, b, lines))
                ordered.extend(lines)
            pages.append((page.page_number, ordered))
            bitmap = None
            for kind, box, text in regions(page, sections, split):
                if bitmap is None:
                    bitmap = page.to_image(resolution=216, antialias=True)
                x, y, right, bottom = box
                pad = 0 if kind == "images" else 4
                bounds = (
                    max(page.bbox[0], x - pad),
                    max(page.bbox[1], y - pad),
                    min(page.bbox[2], right + pad),
                    min(page.bbox[3], bottom + pad),
                )
                if bounds[0] >= bounds[2] or bounds[1] >= bounds[3]:
                    continue
                name = f"{kind}/{len(records[kind]) + 1:03}_p{page.page_number}.png"
                (folder / kind).mkdir(exist_ok=True)
                pixels = tuple(
                    round((v - bitmap.bbox[i % 2]) * bitmap.scale)
                    for i, v in enumerate(bounds)
                )
                crop = bitmap.original.crop(pixels)
                if kind == "figures":
                    ink = ImageChops.invert(crop.convert("L")).getbbox()
                    if not ink:
                        continue
                    crop = crop.crop(ink)
                    bounds = tuple(
                        bounds[i % 2] + v / bitmap.scale for i, v in enumerate(ink)
                    )
                crop.save(folder / name)
                records[kind].append(
                    dict(
                        page=page.page_number,
                        file=name,
                        bbox=[round(v, 2) for v in bounds],
                        text=text,
                    )
                )
            page.close()
    refs = records["references"] = bibliography(pages)
    (folder / "references.txt").write_text(
        "".join(f"[{r['number']}] {r['text']}\n" for r in refs), encoding="utf-8"
    )
    if ocr_device and not blocks:
        from math_ocr import recognize

        blocks = recognize(folder, records["equations"], ocr_device, ocr_engine)
    if blocks:
        records["latex"] = blocks
        (folder / "equations.tex").write_text(
            "\n\n".join(block["latex"] for block in blocks) + "\n", encoding="utf-8"
        )
    (folder / "manifest.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
    )
