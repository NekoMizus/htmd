#!/usr/bin/env python3
import argparse
from datetime import date
from html import escape
from math import isnan
from os.path import relpath
from pathlib import Path
import re
import shlex
import sys
from urllib.parse import quote


HEADING_ATTRIBUTES = re.compile(
    r"[ \t]+\{[ \t]*([#.][A-Za-z0-9_-]+(?:[ \t]+[#.][A-Za-z0-9_-]+)*)[ \t]*\}\Z"
)
BLOCK_NAME = r"[A-Za-z0-9_-]+"
TEMPLATE_MARKER = re.compile(
    rf"\{{%\s*(?:block\s+({BLOCK_NAME})|title|meta\s+({BLOCK_NAME})"
    r"|directory(?=\s|%\})([^\r\n]*?))\s*%\}"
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


def page_title(path, metadata):
    title = metadata.get("title")
    if isinstance(title, str) and title.strip():
        return title
    return Path(path).stem.replace("_", " ") if path not in (None, "-") else ""


def metadata_sort_key(value):
    if isinstance(value, float) and isnan(value):
        return None
    if isinstance(value, (int, float)):
        return (0, value)
    if isinstance(value, date):
        return (1, value.isoformat().casefold())
    if isinstance(value, str) and value.strip():
        return (1, value.casefold())
    return None


def render_directory(arguments, link_base):
    try:
        parts = shlex.split(arguments)
    except ValueError as error:
        raise ValueError(f"invalid directory marker: {error}") from error
    if not parts or not parts[0]:
        raise ValueError("expected a directory path in the directory marker")

    directory = Path(parts[0])
    options = parts[1:]
    sort_field = None
    descending = False
    sort_option = options[0] if options else ""
    sort = re.fullmatch(rf"({BLOCK_NAME})(?::(asc|desc))?", sort_option, re.IGNORECASE)
    if sort is not None and not re.fullmatch(r"-?[0-9]+", sort_option):
        options.pop(0)
        sort_field, direction = sort.groups()
        descending = (direction or "desc").lower() == "desc"
    elif ":" in sort_option:
        raise ValueError("expected KEY, KEY:asc, or KEY:desc in the directory marker")
    limit = options[0].removeprefix("count=") if options else "5"
    if len(options) > 1 or not re.fullmatch(r"[0-9]+", limit):
        raise ValueError(
            f"invalid directory count {' '.join(options)!r}. Use a nonnegative integer "
            "such as 10 or count=10"
        )
    count = int(limit)

    paths = sorted(
        (path for path in directory.iterdir()
         if path.suffix.lower() in {".md", ".markdown"} and path.is_file()),
        key=lambda path: (path.name.casefold(), path.name),
    )
    ranked_pages = []
    unranked_pages = []
    candidates = paths if sort_field is not None and count > 0 else paths[:count]
    for path in candidates:
        metadata, _ = read_document(str(path))
        page = (path, page_title(path, metadata))
        sort_key = metadata_sort_key(metadata.get(sort_field)) if sort_field is not None else None
        if sort_key is None:
            unranked_pages.append(page)
        else:
            ranked_pages.append((sort_key, page))
    ranked_pages.sort(key=lambda entry: entry[0], reverse=descending)
    pages = [page for _, page in ranked_pages] + unranked_pages

    links = ["<ul>"]
    for path, title in pages[:count]:
        href = quote(Path(relpath(path.with_suffix(".html"), link_base)).as_posix())
        links.append(f'<li><a href="{href}">{escape(title)}</a></li>')
    links.append("</ul>")
    return "\n".join(links)


def render_template(template_path, assignments, markdown, parser, output_path=None):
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
    markers = list(TEMPLATE_MARKER.finditer(template))
    names = {match[1] for match in markers if match[1] is not None}
    if not names and not any(match[3] is not None for match in markers):
        parser.error(f"template {str(template_path)!r} has no block or directory markers")
    missing = names - sources.keys()
    unknown = sources.keys() - names
    if missing:
        parser.error(f"missing assignments for template blocks: {', '.join(sorted(missing))}")
    if unknown:
        parser.error(f"unknown template blocks: {', '.join(sorted(unknown))}")

    documents = {name: read_document(path) for name, path in sources.items()}
    blocks = {name: markdown.render(body) for name, (_, body) in documents.items()}
    primary = next((name for name, path in sources.items() if path != "-"), next(iter(sources), None))
    metadata = documents[primary][0] if primary is not None else {}
    title = escape(page_title(sources.get(primary), metadata))
    link_base = output_path.parent if output_path is not None else Path.cwd()

    def replace_marker(match):
        block, key, directory = match.groups()
        if block is not None:
            return blocks[block]
        if directory is not None:
            return render_directory(directory, link_base)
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
        help="HTML template with block, title, meta, and {%% directory PATH ... %%} markers",
    )
    parser.add_argument("-o", "--output", type=Path, help="HTML file (default: stdout)")
    args = parser.parse_intermixed_args()

    if args.template is None and len(args.inputs) > 1:
        parser.error("multiple inputs require --template")

    try:
        from markdown_it import MarkdownIt
        from markdown_it.renderer import RendererHTML
        from mdit_py_plugins.attrs import attrs_block_plugin, attrs_plugin
        from mdit_py_plugins.container import container_plugin

        markdown = MarkdownIt("commonmark", {"html": False})
        allowed_attributes = ("id", "class")
        markdown.use(attrs_block_plugin, allowed=allowed_attributes)
        markdown.use(attrs_plugin, allowed=allowed_attributes, spans=True)
        markdown.use(
            container_plugin,
            "div",
            validate=lambda params, _markup: params.strip() == "div",
            render=RendererHTML.renderToken,
        )
        markdown.core.ruler.before("inline", "heading_attributes", heading_attributes)
        if args.template is None:
            _, body = read_document(args.inputs[0] if args.inputs else "-")
            html = markdown.render(body)
        else:
            html = render_template(args.template, args.inputs, markdown, parser, args.output)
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
