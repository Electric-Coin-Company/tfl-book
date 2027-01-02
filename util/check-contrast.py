#!/usr/bin/env python3
"""Check that the book's themes meet the contrast that WCAG 2 recommends.

For each of mdBook's five themes, the colours are the theme's variables as the built book has
them (build/html/css/variables*.css) with the overrides of css/custom.css on top. Each pair
below is a foreground on the background it is drawn over, and its contrast ratio is held to
WCAG 2.2's level AA: 4.5 to 1 for text (success criterion 1.4.3), and 3 to 1 for the parts of
controls that are not text (1.4.11). Where a rule of css/custom.css gives one theme's
admonitions or their titles a ground of their own, text and links are held to 4.5 to 1 on that
ground as well. Run after the book is built; exits 1 and lists every pair that falls short.
With `--list`, it prints every pair's ratio.

A translucent colour is laid over the background before it is measured. A `color-mix()` of two
colours in sRGB is read. A value in a form that this cannot read fails the check, so that a
pair is not passed by being skipped.

This is the check of the Post-Quantum Zcash book, with this book's paths:
https://github.com/zcash/pqzcash/blob/b0076eab3a62c6526fb96ccb071a357467ea7845/scripts/check-contrast.py
It has pairs for admonitions and checks their other grounds, and it has not that book's pair
for a DRAFT badge, which this book does not have. That repository is licensed under MIT or Apache-2.0, and this copy is under this
repository's MIT licence.
"""

import colorsys
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THEMES = ("light", "rust", "coal", "navy", "ayu")
TEXT, CONTROL = 4.5, 3.0
# (what it is, foreground, background, the least ratio). A foreground or background is a
# variable's name, or a tuple of a variable over another for a translucent one.
PAIRS = (
    ("body text", "--fg", "--bg", TEXT),
    ("links", "--links", "--bg", TEXT),
    ("text in a table's header", "--fg", "--table-header-bg", TEXT),
    ("text in a table's alternate rows", "--fg", "--table-alternate-bg", TEXT),
    ("text in a block quote", "--fg", "--quote-bg", TEXT),
    # At its size the title is large text, for which 3 to 1 would do; it is the book's name,
    # and is held to the level of ordinary text.
    ("the book's title in the menu bar", "--menu-title", "--bg", TEXT),
    ("the menu bar's controls", "--icons", "--bg", CONTROL),
    ("the menu bar's controls under the pointer", "--icons-hover", "--bg", CONTROL),
    ("sidebar text", "--sidebar-fg", "--sidebar-bg", TEXT),
    ("the sidebar's active entry", "--sidebar-active", "--sidebar-bg", TEXT),
    (
        "a section without a page, in the sidebar",
        "--sidebar-non-existant",
        "--sidebar-bg",
        TEXT,
    ),
    ("text in an admonition", "--admonition-fg", "--admonition-bg", TEXT),
    ("a link in an admonition", "--links", "--admonition-bg", TEXT),
)
# Where a variable has no value of its own, the one whose value it takes.
FALLBACK = {"--menu-title": "--icons"}


def selectors_of(prelude):
    """A rule's selectors: the parts between the commas that are outside any parentheses."""
    parts, depth, start = [], 0, 0
    for at, c in enumerate(prelude):
        depth += (c == "(") - (c == ")")
        if c == "," and depth == 0:
            parts.append(prelude[start:at].strip())
            start = at + 1
    return [*parts, prelude[start:].strip()]


def rules(css):
    """Each rule of a stylesheet as (its selectors, the text of its declarations)."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        yield selectors_of(m.group(1)), m.group(2)


def blocks(css):
    """Each rule of a stylesheet as (its selectors, its custom properties)."""
    for selectors, declarations in rules(css):
        yield selectors, dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", declarations))


def grounds(theme, css):
    """The grounds that rules for this theme alone give admonitions and their titles.

    Each is (the rule's first selector, the colour). A rule for an icon is left out: its
    `background-color` is the colour of the icon itself, which is drawn through a mask.
    """
    for selectors, declarations in rules(css):
        ground = re.search(r"(?<![\w-])background-color\s*:\s*([^;]+);", declarations)
        own = all(s.startswith(f".{theme} ") and "admoni" in s for s in selectors)
        if ground and own and not any("::before" in s for s in selectors):
            yield selectors[0], ground.group(1)


def variables(theme, sheets):
    """The theme's custom properties: the root's, then the theme's own, in the sheets' order."""
    found = {}
    for names in ((":root",), ("." + theme,)):
        for css in sheets:
            for selectors, properties in blocks(css):
                if any(s in names for s in selectors):
                    found |= properties
    return found


def colour(value, found, depth=0):
    """(red, green, blue, alpha) of a CSS colour, components in 0 to 1, or None."""
    value = value.strip()
    if m := re.fullmatch(r"var\((--[\w-]+)\)", value):
        return colour(found[m.group(1)], found, depth + 1) if depth < 8 else None
    if m := re.fullmatch(r"#([0-9a-fA-F]{3,8})", value):
        digits = m.group(1)
        if len(digits) in (3, 4):
            digits = "".join(d * 2 for d in digits)
        parts = [int(digits[i : i + 2], 16) / 255 for i in range(0, len(digits), 2)]
        return (*parts[:3], parts[3] if len(parts) == 4 else 1.0)
    number = r"\s*([\d.]+)%?\s*"
    if m := re.fullmatch(rf"hsla?\({number},{number},{number}(?:,{number})?\)", value):
        hue, saturation, lightness = (float(g) for g in m.groups()[:3])
        rgb = colorsys.hls_to_rgb(hue / 360, lightness / 100, saturation / 100)
        return (*rgb, float(m.group(4)) if m.group(4) else 1.0)
    if m := re.fullmatch(rf"rgba?\({number},{number},{number}(?:,{number})?\)", value):
        rgb = [float(g) / 255 for g in m.groups()[:3]]
        return (*rgb, float(m.group(4)) if m.group(4) else 1.0)
    if m := re.fullmatch(
        r"color-mix\(in srgb,\s*(.+?)\s+([\d.]+)%\s*,\s*(.+?)\s*\)", value
    ):
        first, second = (
            colour(m.group(1), found, depth + 1),
            colour(m.group(3), found, depth + 1),
        )
        if first is None or second is None:
            return None
        share = float(m.group(2)) / 100
        return tuple(share * a + (1 - share) * b for a, b in zip(first, second))
    return None


def over(top, bottom):
    """A colour laid over an opaque one."""
    alpha = top[3]
    return (*(alpha * t + (1 - alpha) * b for t, b in zip(top[:3], bottom[:3])), 1.0)


def luminance(c):
    linear = [
        v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c[:3]
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def ratio(a, b):
    lighter, darker = sorted((luminance(a), luminance(b)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def resolve(spec, found):
    """The opaque colour of a variable, or of a variable laid over another."""
    names = spec if isinstance(spec, tuple) else (spec,)
    colours = []
    for name in names:
        value = found.get(name) or found.get(FALLBACK.get(name, ""))
        c = colour(value, found) if value else None
        if c is None:
            return None
        colours.append(c)
    result = colours[-1]
    for c in reversed(colours[:-1]):
        result = over(c, result)
    return result


def main():
    built = sorted((ROOT / "build" / "html" / "css").glob("variables*.css"))
    if len(built) != 1:
        sys.exit(
            "check-contrast: build the book first; its variables stylesheet was not found"
        )
    sheets = [built[0].read_text(), (ROOT / "css" / "custom.css").read_text()]
    short = []

    def measure(theme, what, front, back, least):
        if back is None or front is None:
            short.append(f"{theme}: {what}: a colour could not be read")
            return
        got = ratio(over(front, back), back)
        if "--list" in sys.argv:
            print(f"{theme:6} {got:5.1f}  (needs {least})  {what}")
        if got < least:
            short.append(f"{theme}: {what} is {got:.1f} to 1, and needs {least}")

    for theme in THEMES:
        found = variables(theme, sheets)
        for what, fg, bg, least in PAIRS:
            measure(theme, what, resolve(fg, found), resolve(bg, found), least)
        for selector, value in grounds(theme, sheets[1]):
            back = colour(value, found)
            for what, fg in (("text", "--admonition-fg"), ("a link", "--links")):
                measure(theme, f"{what} on the ground of `{selector}`", resolve(fg, found), back, TEXT)
    if short:
        sys.exit(
            "The book's themes fall short of WCAG's contrast:\n  " + "\n  ".join(short)
        )
    print("the themes meet WCAG's contrast")


if __name__ == "__main__":
    main()
