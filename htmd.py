#!/usr/bin/env python3
import argparse
from html import escape
from pathlib import Path
import re
import sys


HEADING_ATTRIBUTES = re.compile(
    r"[ \t]+\{[ \t]*([#.][A-Za-z0-9_-]+(?:[ \t]+[#.][A-Za-z0-9_-]+)*)[ \t]*\}\Z"
)
BLOCK_NAME = r"[A-Za-z0-9_-]+"
TEMPLATE_MARKER = re.compile(rf"\{{%\s*(?:block\s+({BLOCK_NAME})|title)\s*%\}}")


def heading_attributes(state):
    for index, heading in enumerate(state.tokens):
        if heading.type != "heading_open":
            continue
        inline = state.tokens[index + 1]
        match = HEADING_ATTRIBUTES.search(inline.content)
        if match is None:
            continue

        inline.content = inline.content[:match.start()]
        for attribute in match[1].split():
            if attribute.startswith("#"):
                heading.attrSet("id", attribute[1:])
            else:
                heading.attrJoin("class", attribute[1:])


def read_markdown(path):
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def render_template(template_path, assignments, markdown, parser):
    sources = {}
    for assignment in assignments:
        name, _, path = assignment.partition("=")
        if not re.fullmatch(BLOCK_NAME, name) or not path:
            parser.error(f"expected NAME=MARKDOWN_FILE, got {assignment!r}")
        if name in sources:
            parser.error(f"duplicate assignment for block {name!r}")
        sources[name] = path

    if list(sources.values()).count("-") > 1:
        parser.error("only one template block can read from stdin")

    template = template_path.read_text(encoding="utf-8")
    names = set(TEMPLATE_MARKER.findall(template)) - {""}
    if not names:
        parser.error(f"template {str(template_path)!r} has no {{% block NAME %}} placeholders")
    missing = names - sources.keys()
    unknown = sources.keys() - names
    if missing:
        parser.error(f"missing assignments for template blocks: {', '.join(sorted(missing))}")
    if unknown:
        parser.error(f"unknown template blocks: {', '.join(sorted(unknown))}")

    blocks = {name: markdown.render(read_markdown(path)) for name, path in sources.items()}
    title = next((Path(path).stem for path in sources.values() if path != "-"), "")
    title = escape(title.replace("_", " "))
    return TEMPLATE_MARKER.sub(lambda match: title if match[1] is None else blocks[match[1]], template)


def main():
    parser = argparse.ArgumentParser(
        description="Convert Markdown to HTML, optionally filling a template.",
        epilog="Example: %(prog)s -t layout.html main=article.md sidebar=links.md -o page.html",
    )
    parser.add_argument(
        "inputs", nargs="*", metavar="INPUT",
        help="Markdown file (default: stdin), or NAME=MARKDOWN_FILE assignments with --template",
    )
    parser.add_argument(
        "-t", "--template", type=Path,
        help="HTML template with {%% block NAME %%} and {%% title %%} markers",
    )
    parser.add_argument("-o", "--output", type=Path, help="HTML file (default: stdout)")
    args = parser.parse_intermixed_args()

    if args.template is None and len(args.inputs) > 1:
        parser.error("multiple inputs require --template")

    try:
        from markdown_it import MarkdownIt
        from mdit_py_plugins.attrs import attrs_block_plugin, attrs_plugin
    except ModuleNotFoundError:
        parser.exit(
            1, "Install the Markdown parser with: python3 -m pip install -r requirements.txt\n"
        )

    try:
        markdown = MarkdownIt("commonmark", {"html": False})
        allowed_attributes = ("id", "class")
        markdown.use(attrs_block_plugin, allowed=allowed_attributes)
        markdown.use(attrs_plugin, allowed=allowed_attributes, spans=True)
        markdown.core.ruler.before("inline", "heading_attributes", heading_attributes)
        if args.template is None:
            html = markdown.render(read_markdown(args.inputs[0] if args.inputs else "-"))
        else:
            html = render_template(args.template, args.inputs, markdown, parser)
        if args.output is None:
            sys.stdout.write(html)
        else:
            args.output.write_text(html, encoding="utf-8")
    except (OSError, UnicodeError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
