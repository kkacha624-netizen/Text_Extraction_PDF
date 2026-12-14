import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

from assets import export_assets
from math_ocr import prepare, recognize


class OcrTests(unittest.TestCase):
    def test_crop_number(self):
        image = Image.new("RGB", (500, 60), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((10, 10, 300, 50), fill="black")
        draw.rectangle((465, 10, 480, 50), fill="black")
        self.assertEqual(prepare(image, "x = y (1)").width, 311)
        self.assertEqual(prepare(image, "x = y").width, 491)

    @patch("math_ocr.create_model")
    def test_ocr_metadata(self, factory):
        factory.return_value = (lambda image: r"\sqrt{x}", "cpu")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            Image.new("L", (100, 50), 0).save(folder / "eq.png")
            item = dict(file="eq.png", page=2, text="x")
            result = recognize(folder, [item, item], "auto")
            factory.assert_called_once_with("auto")
            self.assertEqual(result[0]["latex"], "\\[\n\\sqrt{x}\n\\]")
            self.assertEqual(result[1]["page"], 2)
            self.assertEqual(result[0]["device"], "cpu")

    @patch("math_ocr.recognize")
    def test_source_priority(self, ocr):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "assets"
            blocks = [dict(source="main.tex", latex="$$x$$")]
            export_assets(
                Path(__file__).parent / "二段組.pdf", folder, "auto", blocks, "auto"
            )
            ocr.assert_not_called()
            self.assertEqual(
                json.loads((folder / "manifest.json").read_text(encoding="utf8"))[
                    "latex"
                ],
                blocks,
            )

    @patch("math_ocr.create_model")
    def test_no_equations(self, factory):
        self.assertEqual(recognize(None, [], "auto"), [])
        factory.assert_not_called()

    @patch("math_ocr.create_model")
    @patch("math_ocr.create_paddle_model")
    def test_paddle_selection(self, paddle, pix):
        paddle.return_value = (lambda image: "10000", "cpu")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            Image.new("L", (100, 50), 0).save(folder / "eq.png")
            item = dict(file="eq.png", page=3, text="10000")
            (block,) = recognize(folder, [item], "cpu", "paddle")
        pix.assert_not_called()
        paddle.assert_called_once_with("cpu")
        self.assertEqual(block["method"], "PP-FormulaNet_plus-L")
        self.assertEqual(block["missing_numbers"], [])
        self.assertIn("10000", block["latex"])

    def test_edit_similarity(self):
        from compare_ocr import similarity

        self.assertEqual(similarity("", ""), 1)
        self.assertEqual(similarity("abc", "abc"), 1)
        self.assertAlmostEqual(similarity("10000", "1000"), 0.8)
        self.assertAlmostEqual(similarity("abc", "axc"), 2 / 3)
