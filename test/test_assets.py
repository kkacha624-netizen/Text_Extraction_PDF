import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from assets import bibliography, export_assets


class AssetTests(unittest.TestCase):
    def test_years_and_appendix(self):
        pages = [
            (1, [{"text": t} for t in ("References", "[1] Author", "2017.", "1")]),
            (2, [{"text": t} for t in ("[2] Other", "2006.")]),
            (3, [{"text": "Appendix"}]),
        ]
        self.assertEqual(
            bibliography(pages),
            [
                dict(number=1, page=1, text="Author 2017."),
                dict(number=2, page=2, text="Other 2006."),
            ],
        )

    def test_paper(self):
        pdf = Path(__file__).resolve().parents[1] / "verification/1706.03762.pdf"
        if not pdf.exists():
            self.skipTest("Download arXiv 1706.03762 for integration testing")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "result"
            export_assets(pdf, folder, "auto")
            data = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
            for kind, pages in (
                ("images", [3, 4, 4]),
                ("equations", [4, 5, 5, 6, 7]),
                ("figures", [3, 4, 13, 14, 15]),
            ):
                self.assertEqual([r["page"] for r in data[kind]], pages)
                for item in data[kind]:
                    with Image.open(folder / item["file"]) as image:
                        self.assertLess(image.convert("L").getextrema()[0], 128)
            refs = data["references"]
            self.assertEqual([r["number"] for r in refs], list(range(1, 41)))
            self.assertTrue(refs[17]["text"].endswith("2017."))
            self.assertTrue(refs[28]["text"].endswith("2006."))
            self.assertTrue(refs[-1]["text"].endswith("August 2013."))

    def test_resnet(self):
        data = self.extract_paper("1512.03385")
        self.assertEqual([r["page"] for r in data["figures"]], [1, 2, 4, 5, 6, 8, 8])
        self.assertLess(data["figures"][2]["bbox"][1], 100)
        self.assertEqual([r["page"] for r in data["equations"]], [3, 3])
        self.assertEqual([r["number"] for r in data["references"]], list(range(1, 51)))
        self.assertTrue(data["references"][-1]["text"].endswith("2014."))

    def test_bert(self):
        data = self.extract_paper("1810.04805")
        self.assertEqual([r["page"] for r in data["figures"]], [3, 5, 13, 15, 16])
        self.assertEqual(data["equations"], [])
        refs = data["references"]
        self.assertEqual(len(refs), 56)
        self.assertTrue(refs[0]["text"].startswith("Alan Akbik"))
        self.assertTrue(refs[-1]["text"].endswith("19–27."))

    def extract_paper(self, name):
        pdf = Path(__file__).resolve().parents[1] / "verification" / f"{name}.pdf"
        if not pdf.exists():
            self.skipTest(f"Download arXiv {name} for integration testing")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "result"
            export_assets(pdf, folder, "auto")
            return json.loads((folder / "manifest.json").read_text(encoding="utf8"))

    def test_hanging_indent(self):
        lines = [
            dict(x0=x, margin=10, text=t)
            for x, t in [
                (10, "References"),
                (10, "Author One"),
                (20, "2020."),
                (10, "Author Two"),
                (10, "Appendix"),
            ]
        ]
        refs = bibliography([(1, lines)])
        self.assertEqual([r["text"] for r in refs], ["Author One 2020.", "Author Two"])

    def test_numbered_reference_continues_without_a_new_marker(self):
        pages = [
            (1, [{"text": "References"}, {"text": "[1] Author"}]),
            (2, [{"text": "A Survey of Methods."}]),
            (3, [{"text": "Appendix A"}]),
        ]
        self.assertEqual(bibliography(pages)[0]["text"], "Author A Survey of Methods.")
