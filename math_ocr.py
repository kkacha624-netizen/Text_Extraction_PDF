"""Optional local OCR for the display equations detected in a PDF."""

import hashlib
import os
import re
import urllib.request
from argparse import Namespace
from pathlib import Path
from time import perf_counter

from PIL import Image, ImageChops, ImageOps


def prepare(image, text):
    """Trim isolated right-aligned equation numbers before recognition."""
    gray = image.convert("L")
    ink = ImageChops.invert(gray)
    if re.search(r"\(\d+\)\s*(?:\n|$)", text):
        occupied = ink.resize((ink.width, 1), Image.Resampling.BOX)
        gaps = re.finditer("0+", "".join("1" if x else "0" for x in occupied.tobytes()))
        for gap in gaps:
            if (
                gap.start() > gray.width * 0.45
                and gap.end() > gray.width * 0.84
                and gap.end() < gray.width
                and gap.end() - gap.start() > gray.width * 0.04
            ):
                ink = ink.crop((0, 0, gap.start(), gray.height))
                break
    box = ink.getbbox()
    if not box:
        raise ValueError("数式画像が空です")
    return ImageOps.expand(gray.crop(box), border=10, fill=255).convert("RGB")


def checkpoint():
    root = Path(__file__).resolve().parent / ".ocr-models"
    root.mkdir(exist_ok=True)
    for name, digest in {
        "weights.pth": "a63d9141c53d266cb682fb5a8bd83bd5cbe283145e0e78ebdc0f895195a1dfaa",
        "image_resizer.pth": "1c3820659985ad142b526490bb25c23d977176ac2073591b3bddada692718458",
    }.items():
        path = root / name
        if path.exists():
            data = path.read_bytes()
        else:
            url = f"https://github.com/lukas-blecher/LaTeX-OCR/releases/download/v0.0.1/{name}"
            with urllib.request.urlopen(url, timeout=120) as response:  # noqa: S310
                data = response.read(110_000_000)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"OCRモデルのSHA-256不一致: {path}")
        if not path.exists():
            path.write_bytes(data)
    return str(root / "weights.pth")


def create_model(device):
    os.environ.setdefault("NO_ALBUMENTATIONS_UPDATE", "1")
    try:
        import torch
        from pix2tex.cli import LatexOCR
    except ImportError as exc:
        raise RuntimeError(
            f"requirements-ocr.txt をインストールしてください ({exc})"
        ) from exc
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDAが利用できません。--ocr-device cpu を指定してください")
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        torch.set_num_threads(min(4, torch.get_num_threads()))
    args = Namespace(
        config="settings/config.yaml",
        checkpoint=checkpoint(),
        no_cuda=device == "cpu",
        no_resize=False,
    )
    model = LatexOCR(args)
    model.args.temperature = 0.01
    return model, device


PADDLE_MODEL = "PP-FormulaNet_plus-L"


def create_paddle_model(device):
    try:
        import numpy as np
        import paddle
        from paddleocr import FormulaRecognition
    except ImportError as exc:
        raise RuntimeError(
            f"requirements-paddle.txt を確認してください ({exc})"
        ) from exc
    cuda = paddle.is_compiled_with_cuda() and paddle.device.cuda.device_count() > 0
    if device == "cuda" and not cuda:
        raise RuntimeError("GPU版PaddlePaddleとCUDA対応デバイスが必要です")
    if device == "auto":
        device = "cuda" if cuda else "cpu"
    path = Path(__file__).resolve().parent / ".ocr-models" / PADDLE_MODEL
    predictor = FormulaRecognition(
        model_name=PADDLE_MODEL,
        model_dir=str(path) if path.is_dir() else None,
        device="gpu:0" if device == "cuda" else "cpu",
        cpu_threads=4,
        enable_mkldnn=False,
    )

    def predict(image):
        bgr = np.asarray(image)[:, :, ::-1].copy()
        return next(iter(predictor.predict(input=bgr, batch_size=1)))["rec_formula"]

    return predict, device


def recognize(folder, equations, device, engine="pix2tex"):
    if not equations:
        return []
    factory = create_paddle_model if engine == "paddle" else create_model
    model, actual = factory(device)
    blocks = []
    for item in equations:
        with Image.open(folder / item["file"]) as image:
            prepared = prepare(image, item["text"])
        # Convert the 216 dpi crop to roughly 150 dpi for pix2tex.
        if engine == "pix2tex":
            prepared = prepared.resize(
                tuple(round(n * 0.7) for n in prepared.size), Image.Resampling.LANCZOS
            )
        start = perf_counter()
        result = model(prepared).strip()
        if not result:
            raise ValueError(f"数式を認識できませんでした: {item['file']}")
        blocks.append(
            dict(
                source=item["file"],
                page=item["page"],
                method=PADDLE_MODEL if engine == "paddle" else "pix2tex",
                review_required=True,
                missing_numbers=sorted(
                    set(re.findall(r"\d{3,}", item["text"]))
                    - set(re.findall(r"\d{3,}", result.replace(" ", "")))
                ),
                device=actual,
                seconds=round(perf_counter() - start, 3),
                latex="\\[\n" + result + "\n\\]",
            )
        )
    return blocks
