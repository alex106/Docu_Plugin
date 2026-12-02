---
name: docu-create-pdf
description: Use only when the user explicitly asked for a PDF and there is no existing Markdown file to convert. If the request does not name PDF or Word, write a Markdown file and do not use this skill.
---

# Create a PDF

If the user explicitly asked for a PDF, call the MCP tool `docu_create_pdf`.

If the user did not name PDF or Word, do not call the tool. Write the document as a Markdown file and report that path. Document, report, export, and file are not a format request.

Pass `markdown` with the document text. Do not pass `source_path`. Optional arguments are `insertions`, `title`, `direction` (`auto`, `rtl`, or `ltr`), and `output_path` ending in `.pdf`.

Image paths in the markdown are relative to the project root. A chart or picture insertion uses `kind` `chart` or `image`, plus `anchor`. The tool returns one relative path. That PDF is the only file you report. Do not leave another format behind.
