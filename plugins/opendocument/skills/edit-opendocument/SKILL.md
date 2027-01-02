---
name: edit-opendocument
description: Use to create or revise ODT, ODS or ODP files natively, or apply OpenDocument review comments, preserving metadata, styles, formulas, comments and media.
---

# Edit OpenDocument Files

- `$inspect-office-package` inventories an existing ODT/ODS/ODP and compares it after an edit. The uncompressed first `mimetype` entry and `META-INF/manifest.xml` make the file a valid package.
- An anchor resolves against `content.xml` plus the relevant text, table/cell, draw/page, or annotation identity.
- `odfpy` handles supported creation and edits. A localized edit in a complex file can patch the narrow XML subtree and leave all other ZIP members as they were.
- Automatic and named style references stay stable only when untouched. Formulas, namespaces, RDF metadata, signatures, macros, embedded objects, tracked changes, annotations, and media are part of the file.
- `prepare_document` (`action="render"`) shows the affected pages/slides/sheets of all three formats; its `omitted`, `missing_characters` and `replaced_fonts` name what it could not draw and which fonts it substituted. It does not recalculate ODS: cached values stay as stored until the person's spreadsheet application opens the file.
- A package comparison with a narrow allowlist shows drift. Normalizing unsupported features away removes them; an edit that would do so is blocked by that incompatibility.
- A person who asks for a change to an ODT, ODS or ODP gets it in that file, as above. When they want to go on with it in Word, Excel, PowerPoint or CLIO's editor, which opens those three formats only, `prepare_document(path, action="modernize")` makes a `.docx`, `.xlsx` or `.pptx` beside it; the ODF file stays as it is, and `not_carried_over` names what the copy lacks, such as form fields, an updating table of contents or speaker notes.
- ODF is canonical. An exported OOXML or PDF is a derived compatibility rendition, not a replacement unless the person asked for conversion.
- `create_artifact` registers the ODF file. It gets a version-bound PDF preview for Clio's viewer automatically, kept in lineage rather than as another deliverable (`pdf_preview=false` omits it). Registering or listing that PDF separately makes it another deliverable. `pdf_previews` reports a failed conversion, which leaves the source registered, and what a preview could not draw.

[opendocument-package.md](references/opendocument-package.md) covers ODF-specific package facts.
