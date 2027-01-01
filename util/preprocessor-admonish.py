#!/usr/bin/env python3
"""mdBook preprocessor: renders the book's admonition blocks.

An admonition is written as a fenced code block whose info string starts with `admonish`:

    ```admonish info "Background"
    The body, in Markdown.
    ```

    ```admonish info collapsible=true title="Why σ + 1?"
    A body that is shown when the reader opens the block.
    ```

The first word after `admonish` is the kind, which selects the colour and the icon. A block
without a title takes its kind as the title.

This stands in for mdbook-admonish (https://github.com/tommilligan/mdbook-admonish), which
does not support mdBook 0.5. For these blocks it writes the markup and the ids that
mdbook-admonish 1.14 wrote, so that css/mdbook-admonish.css still styles them and a link to
an admonition still resolves. Unlike mdbook-admonish, it accepts only the forms shown above,
each starting at the left margin with a fence of three backticks, and it fails the build on
any other block that mentions `admonish`.

`python3 -m doctest util/preprocessor-admonish.py` runs its tests.
"""

import json
import re
import sys

# The kinds that css/mdbook-admonish.css styles.
KINDS = frozenset(
    """
    note abstract summary tldr info todo tip hint important success check done question help
    faq warning caution attention failure fail missing danger error bug example quote cite
    """.split()
)

OPENING = re.compile(r"```admonish(?:[ \t]+(.*))?")
OTHER_FENCE = re.compile(r" {0,3}(```+|~~~+)")
# One setting of a block: a bare quoted title, or `key=value` where the value is a quoted
# string or a word. A quoted string has no escapes.
SETTING = re.compile(r'[ \t]+(?:"([^"\\]*)"|([a-z]+)=(?:"([^"\\]*)"|([a-z]+)))')


class Unsupported(Exception):
    """A block that this preprocessor does not know how to render."""


def parse_header(info):
    """The kind, the title, and whether it is collapsible, from a block's info string.

    >>> parse_header('info "Background"')
    ('info', 'Background', False)
    >>> parse_header('info collapsible=true title="Why σ + 1?"')
    ('info', 'Why σ + 1?', True)
    >>> parse_header("warning")
    ('warning', 'Warning', False)
    >>> try:
    ...     parse_header("info colapsible=true")
    ... except Unsupported as e:
    ...     print(e)
    the setting `colapsible` is not supported
    """
    word = re.match(r"[a-z]+", info)
    kind = word.group() if word else ""
    if kind not in KINDS:
        raise Unsupported(f"`{kind}` is not a kind of admonition")
    title, collapsible = None, None
    at = len(kind)
    while at < len(info.rstrip()):
        setting = SETTING.match(info, at)
        if setting is None:
            raise Unsupported(f"the settings `{info[at:].strip()}` could not be read")
        at = setting.end()
        bare_title, key, string, word = setting.groups()
        if bare_title is not None:
            key, string = "title", bare_title
        if key == "title" and string is not None and title is None:
            title = string
        elif key == "collapsible" and word in ("true", "false") and collapsible is None:
            collapsible = word == "true"
        else:
            raise Unsupported(f"the setting `{key}` is not supported")
    return kind, kind.capitalize() if title is None else title, bool(collapsible)


def anchor(title, used):
    """The id of an admonition with this title, unique among those of the chapter so far.

    Tags are dropped from the title. Of the rest, letters, digits, `_` and `-` are kept, with
    A to Z in lower case; white space becomes `-`; and every other character is dropped.
    `used` counts the admonitions that have had each such id.

    >>> used = {}
    >>> anchor("Discussion of [GKL2020]’s model, (ba<sub>μ</sub>)<sub>i</sub>.", used)
    'admonition-discussion-of-gkl2020s-model-baμi'
    >>> anchor("Info", used), anchor("Info", used), anchor("Info", used)
    ('admonition-info', 'admonition-info-1', 'admonition-info-2')
    """
    text = re.sub(r"<.*?>", "", title).strip()
    kept = []
    for c in text:
        if c.isalnum() or c in "_-":
            kept.append(c.lower() if "A" <= c <= "Z" else c)
        elif c.isspace():
            kept.append("-")
    ident = "admonition-" + "".join(kept)
    seen = used.get(ident, 0)
    used[ident] = seen + 1
    return ident if seen == 0 else f"{ident}-{seen}"


def render(kind, title, collapsible, ident, body):
    """The lines of an admonition's markup.

    The blank lines around the title and the body make them Markdown, which is rendered,
    and not part of the HTML that encloses them, which is passed through as it is.
    """
    outer, heading = ("details", "summary") if collapsible else ("div", "div")
    return [
        "",
        f'<{outer} id="{ident}" class="admonition admonish-{kind}">',
        f'<{heading} class="admonition-title">',
        "",
        title,
        "",
        f'<a class="admonition-anchor-link" href="#{ident}"></a>',
        f"</{heading}>",
        "<div>",
        "",
        *body,
        "",
        "</div>",
        f"</{outer}>",
        "",
    ]


def convert(content):
    """A chapter's text, with each admonition block replaced by its markup.

    >>> print(convert('Before.\\n```admonish success "A *title*"\\nThe body.\\n```\\nAfter.'))
    Before.
    <BLANKLINE>
    <div id="admonition-a-title" class="admonition admonish-success">
    <div class="admonition-title">
    <BLANKLINE>
    A *title*
    <BLANKLINE>
    <a class="admonition-anchor-link" href="#admonition-a-title"></a>
    </div>
    <div>
    <BLANKLINE>
    The body.
    <BLANKLINE>
    </div>
    </div>
    <BLANKLINE>
    After.
    >>> convert("```text\\n```admonish info\\n```") == "```text\\n```admonish info\\n```"
    True
    >>> for unsupported in ("  ```admonish info\\nThe body.\\n  ```", "```admonish info\\nThe body."):
    ...     try:
    ...         convert(unsupported)
    ...     except Unsupported as e:
    ...         print(e)
    line 1: an admonition starts at the left margin, with three backticks
    line 1: the admonition is not closed
    """
    lines = content.split("\n")
    out, used = [], {}
    at = 0
    while at < len(lines):
        line = lines[at]
        opening = OPENING.fullmatch(line.rstrip())
        other = OTHER_FENCE.match(line)
        if opening:
            end = at + 1
            while end < len(lines) and lines[end].rstrip() != "```":
                end += 1
            if end == len(lines):
                raise Unsupported(f"line {at + 1}: the admonition is not closed")
            try:
                kind, title, collapsible = parse_header(opening.group(1) or "")
            except Unsupported as e:
                raise Unsupported(f"line {at + 1}: {e}") from None
            body = lines[at + 1 : end]
            out += render(kind, title, collapsible, anchor(title, used), body)
            at = end + 1
        elif other and "admonish" in line:
            raise Unsupported(
                f"line {at + 1}: an admonition starts at the left margin, with three backticks"
            )
        elif other:
            # Another code block is copied as it is, up to the fence that closes it.
            fence = other.group(1)
            closing = re.compile(rf" {{0,3}}{re.escape(fence[0])}{{{len(fence)},}}[ \t]*")
            end = at + 1
            while end < len(lines) and not closing.fullmatch(lines[end]):
                end += 1
            out += lines[at : end + 1]
            at = end + 1
        else:
            out.append(line)
            at += 1
    return "\n".join(out)


def chapters(items):
    """Every chapter of the book, at any depth."""
    for item in items:
        if isinstance(item, dict) and "Chapter" in item:
            yield item["Chapter"]
            yield from chapters(item["Chapter"]["sub_items"])


def main():
    # mdBook first asks whether the preprocessor supports a renderer. It supports all of them.
    if len(sys.argv) > 1 and sys.argv[1] == "supports":
        sys.exit(0)

    # mdBook sends a pair: the context of the build, and then the book.
    book = json.load(sys.stdin)[1]
    for chapter in chapters(book["items"]):
        try:
            chapter["content"] = convert(chapter["content"])
        except Unsupported as e:
            sys.exit(f"preprocessor-admonish: {chapter['path']}: {e}")
    json.dump(book, sys.stdout)


if __name__ == "__main__":
    main()
