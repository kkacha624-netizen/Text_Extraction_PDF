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
