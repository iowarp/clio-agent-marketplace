---
name: edit-markdown-html
description: Use to create or revise Markdown (.md, .markdown) or static HTML (.html, .htm) document artifacts, preserving structure, links, accessibility and review anchors.
---

# Edit Markdown and Static HTML

- A selected region belongs to an exact artifact version, and the whole source gives its context.
- Heading hierarchy, link targets, alt text, table headers, IDs used by review anchors, and frontmatter keys outside the request are part of the document.
- A static HTML artifact carries no scripts, inline event handlers, active forms, remote execution dependencies, or navigation tricks. Interaction is a Live Web artifact, which goes through its normal consent.
- Semantic HTML carries structure that presentational containers do not. Print styles keep the PDF rendition legible.
- An HTML report, or any page meant to be read, is judged by how it looks. `prepare_document(path, action="render")` lays the page out 1280 pixels wide and pictures all of it, from its top to its end, in pieces of 1500 pixels; `contact_sheets` have six pieces each, and `view_image` on an entry of `images` shows one at full size. `page_count` is the number of pieces and `pages="7-12"` names others; `width=390` shows the page as a phone does. The pictures show overlapping text, a chart that did not draw, a table cut at the edge and uneven spacing, which the source does not. `notes` say what is not in them: a part that scrolls inside the page, or content wider than the window. `omitted` names files the page asks for and did not get.
- A page is usually longer than a browser window, so one window's picture is not the page. Where the browser is at hand, `browser.open(path)` is for using a page that reacts to clicks, and its `screenshot(full_page=True)` has the whole height.
- Markdown is its text, and reading the source is reading the document. The same render exists for a file with formulas, diagrams or pictures that the person reads rendered.
- Markdown structure and HTML parsing are checkable, as are links and assets that resolve locally.
- A save of the canonical source becomes CLIO's new artifact version.
- `create_artifact(..., pdf_preview=true)` gives a new Markdown or HTML deliverable a print preview: the PDF is bound to that version and kept in lineage, not listed as another deliverable. In a batch, each item's `pdf_preview` overrides the call's default.

See [document-quality.md](references/document-quality.md) for completion checks.
