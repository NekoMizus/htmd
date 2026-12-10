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
TEMPLATE_MARKER = re.compile(
    rf"\{{%\s*(?:block\s+({BLOCK_NAME})|title|meta\s+({BLOCK_NAME}))\s*%\}}"
)
FRONT_MATTER = re.compile(
    r"\A\ufeff?---[ \t]*\r?\n(.*?)^(?:---|\.\.\.)[ \t]*(?:\r?\n|\Z)",
    re.MULTILINE | re.DOTALL,
)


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


def read_document(path):
    source = read_markdown(path)
    match = FRONT_MATTER.match(source)
    if match is None:
        return {}, source

    from yaml import YAMLError, safe_load

    source_name = "stdin" if path == "-" else repr(path)
    try:
        metadata = safe_load(match[1])
    except (ValueError, YAMLError) as error:
        raise ValueError(f"{source_name}: invalid YAML front matter: {error}") from error
    if metadata is None:
        metadata = {}
    if not isinstance(metadata, dict):
        raise ValueError(f"{source_name}: YAML front matter must be a mapping")
    return metadata, source[match.end():]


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
    names = {name for name, _ in TEMPLATE_MARKER.findall(template) if name}
    if not names:
        parser.error(f"template {str(template_path)!r} has no {{% block NAME %}} placeholders")
    missing = names - sources.keys()
    unknown = sources.keys() - names
    if missing:
        parser.error(f"missing assignments for template blocks: {', '.join(sorted(missing))}")
    if unknown:
        parser.error(f"unknown template blocks: {', '.join(sorted(unknown))}")

    documents = {name: read_document(path) for name, path in sources.items()}
    blocks = {name: markdown.render(body) for name, (_, body) in documents.items()}
    primary = next((name for name, path in sources.items() if path != "-"), next(iter(sources)))
    metadata, _ = documents[primary]
    title = metadata.get("title")
    if not isinstance(title, str) or not title.strip():
        path = sources[primary]
        title = Path(path).stem.replace("_", " ") if path != "-" else ""
    title = escape(title)

    def replace_marker(match):
        block, key = match.groups()
        if block is not None:
            return blocks[block]
        if key is None:
            return title
        value = metadata.get(key)
        if value is None or isinstance(value, (dict, list, set, bytes)):
            return ""
        return escape(str(value))

    return TEMPLATE_MARKER.sub(replace_marker, template)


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
        help="HTML template with {%% block NAME %%}, {%% title %%}, and {%% meta KEY %%} markers",
    )
    parser.add_argument("-o", "--output", type=Path, help="HTML file (default: stdout)")
    args = parser.parse_intermixed_args()

    if args.template is None and len(args.inputs) > 1:
        parser.error("multiple inputs require --template")

    try:
        from markdown_it import MarkdownIt
        from mdit_py_plugins.attrs import attrs_block_plugin, attrs_plugin

        markdown = MarkdownIt("commonmark", {"html": False})
        allowed_attributes = ("id", "class")
        markdown.use(attrs_block_plugin, allowed=allowed_attributes)
        markdown.use(attrs_plugin, allowed=allowed_attributes, spans=True)
        markdown.core.ruler.before("inline", "heading_attributes", heading_attributes)
        if args.template is None:
            _, body = read_document(args.inputs[0] if args.inputs else "-")
            html = markdown.render(body)
        else:
            html = render_template(args.template, args.inputs, markdown, parser)
        if args.output is None:
            sys.stdout.write(html)
        else:
            args.output.write_text(html, encoding="utf-8")
    except ModuleNotFoundError:
        parser.exit(1, "Install the dependencies with: python3 -m pip install -r requirements.txt\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
