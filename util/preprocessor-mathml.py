#!/usr/bin/env python3
"""mdBook preprocessor: keeps Markdown from reading the text inside KaTeX's MathML.

mdbook-katex is asked for MathML beside its HTML, because the HTML is hidden from screen
readers. It writes each formula's MathML into the chapter as inline HTML, so the text inside
the MathML is read as Markdown, like the rest of the paragraph. That text includes the
formula's TeX source, as an annotation. There, an underscore after a bracket opens emphasis
that a later underscore closes, and the emphasis crosses the MathML's tags.

This runs after mdbook-katex. Inside each formula's MathML, it writes the characters that
Markdown gives a meaning to as character references, and a line break as a space.

Those characters include the ones that smart punctuation changes: quotation marks, hyphens
and full stops. A reference keeps mdbook-graphviz, which runs after this, from making a prime
in a formula's TeX source a typographic apostrophe. But mdbook-graphviz writes out the
chapter again with the references as plain characters, so book.toml also turns off mdBook's
own smart punctuation, which would otherwise change them when it renders the chapter.

`python3 -m doctest util/preprocessor-mathml.py` runs its tests.
"""

import json
import re
import sys

# A formula's MathML, as KaTeX wraps it. MathML has no `<span>`, so the first `</span>` ends it.
MATHML = re.compile(r'<span class="katex-mathml">.*?</span>', re.S)
# The text between one tag and the next.
TEXT = re.compile(r">([^<]+)<")
# KaTeX has already written `<`, `>` and `&` as references.
INERT = {c: f"&#{ord(c)};" for c in "\\`*_[]~|'\"-."}
INERT["\n"] = " "


def protect(content):
    """A chapter's text, with the text inside each formula's MathML made inert to Markdown.

    >>> formula = (
    ...     '<span class="katex"><span class="katex-mathml"><math><mi>x</mi>'
    ...     '<annotation encoding="application/x-tex">(x_1)_i\\n* y\\'</annotation></math></span>'
    ...     '<span class="katex-html" aria-hidden="true">x_1</span></span>'
    ... )
    >>> print(protect("Not _this_, but " + formula + "."))
    Not _this_, but <span class="katex"><span class="katex-mathml"><math><mi>x</mi><annotation encoding="application/x-tex">(x&#95;1)&#95;i &#42; y&#39;</annotation></math></span><span class="katex-html" aria-hidden="true">x_1</span></span>.
    """

    def inert(mathml):
        return TEXT.sub(
            lambda text: ">" + "".join(INERT.get(c, c) for c in text.group(1)) + "<",
            mathml.group(),
        )

    return MATHML.sub(inert, content)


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
        chapter["content"] = protect(chapter["content"])
    json.dump(book, sys.stdout)


if __name__ == "__main__":
    main()
