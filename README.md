# docu

Cursor plugin with one sub-agent and four skills: `docu-create-pdf`, `docu-convert-pdf`, `docu-create-wrd`, and `docu-convert-wrd`.

Copy this directory to `~/.cursor/plugins/local/docu`. Do not symlink it. From the plugin directory, install its dependencies with `python3 -m pip install -r requirements.txt`. PDF output also requires Chromium or WeasyPrint. Reload the window. Set `DOCU_PROJECT` to the absolute path of the project that contains `script/`.

The plugin starts `server.py` over stdio. A call returns one `.pdf` or one `.docx`.
