import io
import tarfile
import unittest

from latex_math import display_math, load_math


class LatexTests(unittest.TestCase):
    def test_delimiters(self):
        blocks = display_math(rb"""% \[comment\]
        $inline$ \[x^2\] $$y$$ \begin{align*}a &= b\end{align*}""")
        self.assertEqual(
            [item["latex"] for item in blocks],
            [r"\[x^2\]", "$$y$$", r"\begin{align*}a &= b\end{align*}"],
        )

    def test_archive_order_and_cycles(self):
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            for name, data in [
                ("unused.tex", rb"$$unused$$"),
                (
                    "main.tex",
                    rb"\begin{document}\input{part}$$b$$\end{document}$$unused$$",
                ),
                ("part.tex", rb"\input{main}$$a$$"),
            ]:
                member = tarfile.TarInfo(name)
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
        self.assertEqual(
            [b["latex"] for b in display_math(buffer.getvalue())], ["$$a$$", "$$b$$"]
        )

    def test_invalid_id(self):
        with self.assertRaises(ValueError):
            load_math(None, "../invalid")

    def test_line_break_and_unmatched_openers(self):
        data = rb"\\[2pt]" + rb"\begin{equation}" * 10000 + rb"\[x\]"
        self.assertEqual([b["latex"] for b in display_math(data)], [r"\[x\]"])

    def test_corrupt_gzip(self):
        import gzip
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.gz"
            path.write_bytes(gzip.compress(b"$$x$$")[:-4])
            with self.assertRaisesRegex(ValueError, "破損"):
                load_math(path, None)

    def test_root_relative_nested_input(self):
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            for name, data in [
                (
                    "paper/main.tex",
                    rb"\begin{document}\input{sections/a}$$z$$\end{document}",
                ),
                ("paper/sections/a.tex", rb"\input{sections/b}"),
                ("paper/sections/b.tex", rb"$$x$$"),
            ]:
                member = tarfile.TarInfo(name)
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
        self.assertEqual(
            [b["latex"] for b in display_math(buffer.getvalue())], ["$$x$$", "$$z$$"]
        )

    def test_display_wrapper_normalization(self):
        from compare_ocr import normalize
        from latex_math import DISPLAY_ENVS

        for env in DISPLAY_ENVS.split("|"):
            self.assertEqual(normalize(r"\begin{" + env + r"}x\end{" + env + "}"), "x")
        self.assertEqual(normalize("$$x$$"), normalize(r"\[x\]"))
