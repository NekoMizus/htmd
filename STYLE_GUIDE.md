# Markdown style guide

`htmd.py` renders CommonMark and adds syntax for HTML IDs and classes. To render this guide with the included template, run these commands from the project directory.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python htmd.py --template style-guide.template.html \
  guide=STYLE_GUIDE.md -o style-guide.html
```

## HTML templates {#html-templates}

Use `--template` (or `-t`) to fill an HTML layout with one or more Markdown files. Put a `{% block name %}` placeholder wherever the rendered HTML should appear. For example, save this layout as `layout.html`.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{% title %} - My Site</title>
</head>
<body>
  <main>{% block main %}</main>
  <aside>{% block sidebar %}</aside>
</body>
</html>
```

Assign a Markdown file to each block using `name=markdownfile`.

```sh
.venv/bin/python htmd.py --template layout.html \
  main=project_notes.md sidebar=links.md -o page.html
```

Without a front matter title, the example renders `<title>project notes - My Site</title>`. The filename fallback drops the extension and replaces underscores with spaces. Keep the site name and separator as literal template text, or use `<title>{% title %}</title>` for the page title alone.

Block names are case-sensitive and can contain letters, digits, underscores, and hyphens. Every named placeholder needs an assignment. If a placeholder appears more than once, the same rendered HTML fills each occurrence. Use `name=-` to read one block from standard input. Omit `-o` to write the rendered page to standard output.

### YAML front matter

Place a YAML mapping between `---` lines at the start of a Markdown file. For example, `project_notes.md` can begin with this metadata.

```markdown
---
title: Project Notes
description: Setup and release notes for the project.
---

# Setup
```

The front matter stays out of the rendered Markdown body. With the template above, the `title` field gives `<title>Project Notes - My Site</title>`. Add `<meta name="description" content="{% meta description %}">` to the template to use the description.

The first Markdown file on the command line supplies metadata for the page. If standard input is the only source, it supplies the metadata. Missing fields render as empty text in `{% meta KEY %}` markers.

### Directory listings

Add a `date` field to each blog post's front matter, for example `date: 2026-12-10`. Add this marker to an HTML template to list the five most recent posts.

```html
<section>
  <h2>Recent posts</h2>
  {% directory blog date %}
</section>
```

The marker produces a `<ul>` of links. `date` sorts newest first by default, and `date:asc` shows the oldest posts first. To show ten, add `count=10` or just `10`. `{% directory blog %}` lists up to five pages in filename order. Quote directory paths with spaces, for example `{% directory "my blog" date %}`.

The directory is relative to where you run htmd. A post at `blog/first_post.md` links to `blog/first_post.html` from a root-level `index.html`. Render the post's HTML separately. The link uses the post's front matter title when present and `first post` otherwise.

## Standard Markdown {#standard-markdown}

### Headings and paragraphs

Use `#` for the title and `##` through `######` for nested headings. Leave a blank line between paragraphs and around block elements. End a line with a backslash for an explicit line break.

```markdown
# Project notes

## Setup

This is the first paragraph.

This is a second paragraph.\
This appears on the next line in the same paragraph.
```

### Emphasis, links, and images

Use `*` for emphasis, `**` for strong emphasis, and backticks for inline code. Give images meaningful alt text. Put a backslash before Markdown punctuation to display it literally, as in `\*`.

```markdown
Use *emphasis*, **strong emphasis**, or `inline_code()`.

[Read the docs](https://example.com/docs)
[Read the reference link][docs]
![A fox sleeping under a tree](images/fox.jpg)

[docs]: https://example.com/docs
```

### Lists, quotes, and dividers

Use `-` for bullets and `1.`, `2.`, and so on for numbered steps. Indent a nested list to align with the text of its parent item. Start quoted lines with `>` and put `---` on a line between blank lines for a divider.

```markdown
- Fruit
  - Apples
  - Pears
- Vegetables

1. Open the file.
2. Make your edits.

> Read the instructions before starting.

---
```

### Code blocks

Wrap code in triple backticks. Add a language name after the opening fence to give the rendered code a language class. The converter escapes embedded HTML in Markdown source.

````markdown
```python
print("Hello, world!")
```
````

## Custom IDs and classes {#custom-ids-and-classes}

Write `{#name}` for an ID and `{.name}` for a class. Combine them as `{#name .first-class .second-class}`. Use a unique ID for each target and reuse classes for elements that share a style. Use letters, digits, hyphens, and underscores in names, and start with a letter for straightforward CSS selectors.

### Headings

Add an attribute group at the end of a heading, with a space before the opening brace. Link to the ID using `#` in the link destination.

```markdown
### Installation {#install .section-title}

[Skip to installation](#install)
```

```html
<h3 id="install" class="section-title">Installation</h3>
<p><a href="#install">Skip to installation</a></p>
```

### Blocks

Put the attributes on their own line immediately above a block, such as a paragraph, heading, quote, or list. Leave a blank line before the attribute line when it follows another paragraph.

```markdown
{#quick-start .note .important}
Save the original before editing it.

{.checklist}
- Back up the file.
- Run the converter.
```

```html
<p id="quick-start" class="note important">Save the original before editing it.</p>
<ul class="checklist">
<li>Back up the file.</li>
<li>Run the converter.</li>
</ul>
```

### Div containers

Start with `::: div` on its own line and close with `:::`. The contents render as Markdown. Add optional IDs and classes on the line above the opening fence.

```markdown
{#setup .note}
::: div
### Before you begin

- Save a **backup**.
- Check the file path.
:::
```

```html
<div id="setup" class="note">
<h3>Before you begin</h3>
<ul>
<li>Save a <strong>backup</strong>.</li>
<li>Check the file path.</li>
</ul>
</div>
```

Use longer fences around nested divs or examples that contain a line of colons. For example, use `:::: div` and `::::` around an inner div with three-colon fences.

### Inline elements

Place the braces directly after a link, image, or inline code span. Wrap other text in square brackets to render it as a `<span>` with attributes.

```markdown
[Read the docs](https://example.com/docs){.button}
![A fox sleeping under a tree](images/fox.jpg){.thumbnail}
Run `htmd.py`{.command} for [**quick** results]{.highlight}.
```

```html
<a href="https://example.com/docs" class="button">Read the docs</a>
```

To display a literal attribute marker, escape the opening brace as in `\{.note}`. Use a class selector such as `.note` in your stylesheet to style all elements with that class.
