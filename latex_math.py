"""Read display math without compiling TeX or unpacking archive paths."""

import gzip
import io
import posixpath
import re
import tarfile
from pathlib import Path

LIMIT = 32 * 1024 * 1024
TOKEN = re.compile(
    r"\\(?:input|include)\s*\{(?P<file>[^{}]+)\}"
    r"|\\begin\{(?P<env>(?:equation|align|gather|multline|eqnarray|alignat|flalign|displaymath)\*?)\}.*?\\end\{(?P=env)\}"
    r"|\\\[.*?\\\]|\$\$.*?\$\$",
    re.S,
)


def bounded_read(stream):
    data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("TeXソースが32 MiBを超えています")
    return data


def read_sources(data):
    if data.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
            data = bounded_read(stream)
    try:
        archive = tarfile.open(fileobj=io.BytesIO(data), mode="r:")
    except tarfile.ReadError:
        return {"main.tex": data.decode("utf-8-sig")}
    files = {}
    with archive:
        for member in archive:
            if member.isfile() and member.name.lower().endswith(".tex"):
                with archive.extractfile(member) as stream:
                    files[posixpath.normpath(member.name)] = bounded_read(
                        stream
                    ).decode("utf-8-sig", errors="replace")
    return files


def display_math(data):
    files = {
        key: re.sub(r"(?<!\\)%[^\n]*", "", value)
        for key, value in read_sources(data).items()
    }
    roots = [key for key, text in files.items() if r"\begin{document}" in text]
    seen = set()
    blocks = []

    def visit(key):
        if key in seen or key not in files:
            return
        seen.add(key)
        text = files[key].split(r"\end{document}", 1)[0]
        for match in TOKEN.finditer(text):
            child = match["file"]
            if child:
                name = posixpath.normpath(
                    posixpath.join(posixpath.dirname(key), child.strip())
                )
                visit(name if name.endswith(".tex") else name + ".tex")
            else:
                blocks.append({"source": key, "latex": match[0]})

    for key in roots or sorted(files):
        visit(key)
    return blocks


def load_math(source: Path | None, arxiv: str | None):
    if arxiv:
        if not re.fullmatch(r"[0-9]{4}\.[0-9]{4,5}(?:v[0-9]+)?", arxiv):
            raise ValueError("arXiv IDが不正です")
        import urllib.request

        # The host and protocol are fixed. Only a numeric paper ID is accepted.
        with urllib.request.urlopen(
            f"https://arxiv.org/src/{arxiv}", timeout=30
        ) as stream:  # noqa: S310
            data = bounded_read(stream)
    else:
        with source.open("rb") as stream:
            data = bounded_read(stream)
    blocks = display_math(data)
    if not blocks:
        raise ValueError("TeXソースに対応する独立数式がありません")
    return blocks
