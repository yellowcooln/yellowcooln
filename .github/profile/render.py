"""Font-independent SVGs. Input is strictly validated, public aggregate data."""

import json
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring

# Outlined Sora digits, Barlow labels and the approved Y_ mark. No external fonts.
OUT = json.loads(Path(__file__).with_name("outlines.json").read_text(encoding="utf-8"))
ICONS = {
    "Stars": "M10 1.7 12.62 7.05 18.55 7.91 14.25 12.05 15.26 17.95 10 15.15 4.74 17.95 5.75 12.05 1.45 7.91 7.38 7.05Z",
    "Forks": "M6.35 4.1a2.15 2.15 0 1 1 -4.3 0 2.15 2.15 0 1 1 4.3 0 M17.95 4.1a2.15 2.15 0 1 1 -4.3 0 2.15 2.15 0 1 1 4.3 0 M4.2 6.25V7.7Q4.2 10 6.5 10H13.5Q15.8 10 15.8 7.7V6.25 M10 10V13.75 M12.15 15.9a2.15 2.15 0 1 1 -4.3 0 2.15 2.15 0 1 1 4.3 0",
    "Releases": "M2.3 3.6Q2.3 2.3 3.6 2.3H9.2Q10.05 2.3 10.68 2.93L17.5 9.75Q18.55 10.8 17.5 11.85L11.85 17.5Q10.8 18.55 9.75 17.5L2.93 10.68Q2.3 10.05 2.3 9.2Z M7.6 6.35a1.25 1.25 0 1 0 -2.5 0 1.25 1.25 0 1 0 2.5 0",
    "Projects": "M1.8 5.15Q1.8 3.6 3.35 3.6H7.35L9.75 6H16.65Q18.2 6 18.2 7.55V14.85Q18.2 16.4 16.65 16.4H3.35Q1.8 16.4 1.8 14.85Z M2.4 8.4H17.65",
}


def num(n):
    return f"{n:.4f}".rstrip("0").rstrip(".") or "0"


def add(root, kind, **attrs):
    return SubElement(
        root,
        kind,
        {k.replace("_", "-"): str(v) if isinstance(v, str) else num(v) for k, v in attrs.items()},
    )


def group(node, x, y, scale=1, **kw):
    return add(node, "g", transform=f"translate({num(x)} {num(y)}) scale({num(scale)})", **kw)


def draw(stats, history, *, mobile=False):
    values = [stats[n.lower()] for n in ICONS]
    if not all(type(n) == int and 0 <= n < 1000000000 for n in values) or not values[-1]:
        raise ValueError("Invalid totals")
    w, h, lead = (366, 74, 62) if mobile else (846, 96, 150)
    step = (w - lead) / len(values)
    root = Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "width": str(w),
            "height": str(h),
            "viewBox": f"0 0 {w} {h}",
            "role": "img",
            "aria-labelledby": "title description",
        },
    )
    add(root, "title", id="title").text = "Yellowcooln • " + ", ".join(
        f"{v:,} {label.lower()}" for label, v in zip(ICONS, values)
    )
    detail = "Public projects owned by yellowcooln, excluding forks, archived projects and the profile repository. Releases exclude prereleases."
    detail += f" Calendar: GitHub contribution levels, {history['from']} to {history['through']}."
    add(root, "desc", id="description").text = detail
    bg = "#100F11"
    fg = "#FFCA18"
    muted = "#DEDDE1"
    line = "#38373C"
    add(
        root,
        "rect",
        x=0.5,
        y=0.5,
        width=w - 1,
        height=h - 1,
        rx=9 if mobile else 12,
        fill=bg,
        stroke="#3A393D",
    )
    if len(history["levels"]) != 364 or not all(
        isinstance(level, int) and 0 <= level <= 4 for level in history["levels"]
    ):
        raise ValueError("Expected 52 full weeks of contribution levels")
    heat = add(root, "g", id="contributions", aria_hidden="true")
    # The same 52 columns sit behind four counters at both screen sizes.
    if mobile:
        sx = (w - lead) / (846 - 150)
        sy = (h - 8) / 96
        heat.set("transform", f"translate({lead - 150 * sx:.6f} 4) scale({sx:.6f} {sy:.6f})")
        heat.set("opacity", "0.83")
    for i, level in enumerate(history["levels"]):
        col, row = divmod(i, 7)
        block, column = divmod(col, 13)
        cx = 150 + (block + 0.5) * 174 + (column - 6) * 12.1
        cy = 48 + (row - 3) * 11
        # Dim cells behind the labels without hiding the public activity pattern.
        alpha = 1.0 if column in (0, 1, 11, 12) else (0.79 if column in (2, 10) else 0.34)
        size = [3, 6, 7, 8, 8.5][level]
        add(
            heat,
            "rect",
            x=cx - size / 2,
            y=cy - size / 2,
            width=size,
            height=size,
            rx=1.2,
            opacity=alpha,
            fill=["#2A292D", "#332E1E", "#473D1D", "#645321", "#8D711C"][level],
        )
    s = 0.268 if mobile else 0.57
    logo = group(root, lead / 2 - s * 94.375, h / 2 - s * 95, s, id="yellowcooln")
    for item in OUT["logo"]:
        add(logo, "path", **item)
    for i, (label, value) in enumerate(zip(ICONS, values)):
        left = lead + i * step
        cx = left + step / 2
        inset = (18 if i == 0 else 24) if mobile else (18 if i == 0 else 27)
        if not mobile or i == 0:
            add(root, "path", d=f"M{left + 0.5:g} {inset}V{h - inset}", stroke=line, fill="none")
        digits = OUT["glyphs"]
        chars = f"{value:,}"
        x = 0
        shapes = []
        for char in chars:
            item = digits[char]
            shapes.append((x, item))
            x += item["advance"] - 26
        low = shapes[0][1]["box"][0]
        high = shapes[-1][0] + shapes[-1][1]["box"][2]
        # Fit only exceptionally long counters. Optical centering uses the ink bounds.
        size = min(0.0245 if mobile else 0.034, (step - (9 if mobile else 32)) / (high - low))
        ypos = (28 if mobile else 37) + 365 * size
        row = group(root, cx - (low + high) * size / 2, ypos, size, fill=fg, id=label.lower())
        for x, digit in shapes:
            add(row, "path", transform=f"translate({num(x)} 0)", d=digit["d"])
        word = OUT["labels"][label]
        ls = 0.0137 if mobile else 0.017
        icon = 0 if mobile else 17
        gap = 0 if mobile else 7
        labelWidth = ls * (word["box"][2] - word["box"][0])
        lx = cx - (labelWidth + icon + gap) / 2
        mid = 52 if mobile else 68
        if icon:
            p = group(root, lx, mid - icon / 2, icon / 20)
            add(
                p,
                "path",
                d=ICONS[label],
                fill="none",
                stroke="#BEBEC7",
                stroke_linejoin="round",
                stroke_linecap="round",
                stroke_width=1.7,
            )
        t = group(root, lx + icon + gap - word["box"][0] * ls, mid + 350 * ls, ls, fill=muted)
        add(t, "path", d=word["d"])
    return tostring(root, encoding="utf-8") + b"\n"
