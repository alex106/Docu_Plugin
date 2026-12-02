---
name: docu-convert-wrd
description: Use only when the user explicitly asked to turn an existing Markdown file into a Word file (.docx). If the request does not name PDF or Word, leave the Markdown file and do not use this skill.
---

# Convert to Word

If the user explicitly asked for a Word file, call the MCP tool `docu_convert_wrd`.

If the user did not name PDF or Word, do not call the tool. The document stays Markdown. Document, report, export, and file are not a format request.

Pass `source_path`, a project-relative path ending in `.md`. Do not pass `markdown`. Optional arguments are `insertions`, `title`, `direction` (`auto`, `rtl`, or `ltr`), and `output_path` ending in `.docx`.

The tool returns one relative path. That Word file is the only file you report.
