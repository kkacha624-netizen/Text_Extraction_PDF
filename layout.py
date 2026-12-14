"""Column detection shared by text and asset extraction."""


def gutter(page, columns):
    if columns == "1":
        return None
    center = (page.bbox[0] + page.bbox[2]) / 2
    if columns == "2":
        return center
    words = page.extract_words(x_tolerance=1)
    radius = page.width * 0.009

    def crossings(x):
        return sum(w["x0"] < x + radius and w["x1"] > x - radius for w in words)

    candidates = [center + i * page.width / 200 for i in range(-6, 7)]
    count, _, split = min((crossings(x), abs(x - center), x) for x in candidates)
    sides = min(crossings(split + offset * page.width) for offset in (-0.18, 0.18))
    if sides >= 2 and count <= sides * 0.28:
        return split
    return None


def header_end(page):
    """Keep a full-width title and author block above a two-column abstract."""
    if page.page_number == 1:
        for word in page.extract_words(x_tolerance=1):
            if (
                word["text"].lower() in {"abstract", "概要"}
                and word["top"] < page.height / 2
            ):
                return word["top"] - 6
    return 0
