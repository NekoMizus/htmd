# htmd

htmd is a Python command-line tool that converts CommonMark to HTML. Render a single Markdown source as an HTML fragment, or combine several Markdown files into a complete page using an HTML template. You can also assign HTML IDs and CSS classes directly in Markdown for section links and custom styling.

## Quick start

Use Python 3.10 or newer. From the project directory, create a virtual environment and install the dependencies listed in [requirements.txt](requirements.txt).

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Create a Markdown file and render it to an HTML fragment.

```sh
printf '# Project notes\n\nA short Markdown example.\n' > notes.md
python htmd.py notes.md -o notes.html
```

To try a complete page, render the included style guide and open `style-guide-preview.html` in your browser.

```sh
python htmd.py -t style-guide.template.html \
  guide=STYLE_GUIDE.md -o style-guide-preview.html
```

## Command-line reference

```text
python htmd.py [INPUT] [-o OUTPUT]
python htmd.py -t TEMPLATE NAME=MARKDOWN_FILE [NAME=MARKDOWN_FILE ...] [-o OUTPUT]
python htmd.py -t TEMPLATE [-o OUTPUT]
python htmd.py --help
```

| Argument | Behavior |
| --- | --- |
| `INPUT` | Render one Markdown file. Pass `-` or omit the input to read from standard input. |
| `-t TEMPLATE`, `--template TEMPLATE` | Use an HTML file with block or directory markers. Title and metadata markers are optional. |
| `NAME=MARKDOWN_FILE` | Fill a template block with rendered Markdown. Use `NAME=-` to read one block from standard input. |
| `-o OUTPUT`, `--output OUTPUT` | Write to the given file, replacing it if it exists. Omit this option to write to standard output. |
| `-h`, `--help` | Show the command usage and options. |

With no input or output paths, htmd works as a filter.

```sh
printf '**Hello**\n' | python htmd.py
```

## HTML templates

Save the following as `layout.html`.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{% title %} - My Site</title>
</head>
<body>
  <main>{% block article %}</main>
  <aside>{% block related %}</aside>
</body>
</html>
```

Use `notes.md` from the quick start and create a second Markdown file for the sidebar.

```sh
printf '## Related\n\n- [Style guide](style-guide-preview.html)\n' > related.md
python htmd.py -t layout.html article=notes.md related=related.md -o page.html
```

Give each distinct block exactly one assignment. Repeated placeholders reuse the same rendered HTML. Names are case-sensitive and may contain letters, digits, underscores, and hyphens. Quote the entire assignment if its path contains spaces, for example `"article=Project notes.md"`.

`{% title %}` uses the front matter's `title` when it contains text. Otherwise, it uses the first Markdown filename on the command line, drops its extension, and replaces underscores with spaces. For example, `project_notes.md` gives `project notes`. Add a site name as literal text in the template, as shown above, or use `<title>{% title %}</title>` for the page title alone.

### YAML front matter

Put an optional YAML mapping between `---` lines at the very start of a Markdown document.

```markdown
---
title: Project notes
description: Setup and release notes for the project.
---

# Setup
```

htmd renders the Markdown body and consumes the front matter. In an HTML template, use `{% meta KEY %}` to insert a top-level value, for example `<meta name="description" content="{% meta description %}">`. Template values are HTML-escaped. Missing, null, and collection values produce empty text.

Both title and metadata come from the first Markdown file on the command line. Standard input supplies them when it is the only source. With standard input and no front matter title, `{% title %}` is empty.

### Directory listings

Use `{% directory PATH [KEY[:asc|:desc]] [COUNT] %}` to generate an HTML list of links to Markdown pages. For example, put this in a blog index template to show up to five posts, newest first.

```html
{% directory blog date %}
```

Give each post a front matter date such as `date: 2026-12-10`. A sort key by itself defaults to descending order. Use `date:asc` for oldest first. Both sort directions are case-insensitive. Omit the sort key for alphabetical filename order. Missing or unsupported sort values go last, and ties use filename order.

The count defaults to five. Use a whole number such as `10` or `count=10`, with or without a sort key. The brackets in the syntax above indicate optional arguments.

Directory paths are relative to the working directory. Quote a path containing spaces. htmd lists the `.md` and `.markdown` files directly in the directory and uses each page's front matter title or formatted filename for the link text.

The links point to the matching `.html` files next to those Markdown sources. They are relative to the output file's directory, or to the working directory when writing to standard output. Render the linked pages separately. A template containing only a directory listing needs no block assignments.

## Markdown syntax

htmd supports standard CommonMark, including headings, lists, links, images, block quotes, and fenced code blocks. Raw HTML in Markdown is escaped. Put page structure and CSS in the HTML template.

Use `{#id}` and `{.class}` to add HTML attributes to headings, blocks, and supported inline elements.

```markdown
## Installation {#install .section-title}

{.note}
Run the setup commands in order.

[Jump to installation](#install){.jump-link}
```

Wrap multiple Markdown blocks in an HTML `<div>` with `::: div` and `:::`. Put attributes on the line above the opening fence.

```markdown
{#setup .note}
::: div
### Before you begin

Save a **backup** of your files.
:::
```

See the [Markdown style guide](STYLE_GUIDE.md) for more syntax examples. The [included template](style-guide.template.html) shows how to add styling and section navigation to a layout.

## License

[MIT](LICENSE)
