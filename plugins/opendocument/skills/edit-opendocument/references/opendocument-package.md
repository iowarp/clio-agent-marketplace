# OpenDocument package facts

- `META-INF/manifest.xml` declares package files and media types.
- `content.xml`, `styles.xml`, `meta.xml`, and `settings.xml` hold the content, the styles, the properties and the view.
- Text annotations use `office:annotation`; change tracking uses dedicated tracked-change structures (`text:changed-region`), which are accepted in a render and in a modern copy.
- Spreadsheet formulas use OpenFormula semantics and cached values.
- Presentation page/draw objects may inherit styles and master pages.
