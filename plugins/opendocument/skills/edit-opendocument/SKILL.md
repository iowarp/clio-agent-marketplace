---
name: edit-opendocument
description: Use to read an ODT, ODS or ODP file, or to change one or apply its review comments through the modern Office copy CLIO makes of it.
---

# Read and change OpenDocument files

- CLIO reads `.odt`, `.ods` and `.odp` and writes none of them (`old_format`): a change goes into a `.docx`, `.xlsx` or `.pptx` beside the file, and the original stays as it is.
- `prepare_document(path, action="modernize")` makes that copy, with the file's pages, styles and objects, and returns its path. `not_carried_over` lists what of this file is not in it, such as form fields, an updating table of contents, speaker notes or links on slides, and is empty when nothing is missing. The person hears of a loss that matters for what they asked. The skill of the copy's format covers the change itself.
- `prepare_document` (`action="render"`) shows the pages, slides or sheets of all three formats; its `omitted`, `missing_characters` and `replaced_fonts` name what it could not draw and which fonts it substituted. An ODS shows the values stored in it, which nothing here calculates again.
- `odfpy` reads content, metadata, annotations and tracked changes that a render does not show. `$inspect-office-package` inventories the package.
- An anchor resolves against `content.xml` plus the relevant text, table/cell, draw/page, or annotation identity; the same place in the copy is found by its text.
- A person whose own work needs OpenDocument can save the finished copy as one from their office application.

[opendocument-package.md](references/opendocument-package.md) covers ODF-specific package facts.
