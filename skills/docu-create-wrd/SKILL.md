---
name: docu-create-wrd
description: Use only when the user explicitly asked for a Word file (.docx) and there is no existing Markdown file to convert. If the request does not name PDF or Word, write a Markdown file and do not use this skill.
---

# Create a Word file

If the user explicitly asked for a Word file, call the MCP tool `docu_create_wrd`.

If the user did not name PDF or Word, do not call the tool. Write the document as a Markdown file and report that path. Document, report, export, and file are not a format request.

Pass `markdown` with the document text. Do not pass `source_path`. Optional arguments are `insertions`, `title`, `direction` (`auto`, `rtl`, or `ltr`), and `output_path` ending in `.docx`.

Image paths in the markdown are relative to the project root. The tool returns one relative path. That Word file is the only file you report.
