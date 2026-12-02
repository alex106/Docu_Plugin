"""Render Markdown to one PDF or Word file."""

from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

from paths import PathRejected, project_root, resolve_inside

_SUFFIX = {"pdf": ".pdf", "docx": ".docx"}
_DIRECTIONS = {"auto", "rtl", "ltr"}
_MARKDOWN_IMAGE_RE = re.compile(
    r"!\[[^\]]*\]\(\s*(?P<src><[^>]+>|[^)\s]+)"
    r"(?:\s+[\"'][^\"']*[\"'])?\s*\)"
)


class DocumentRequestError(ValueError):
    """The call is refused, or rendering failed after cleanup."""


def slug_from_text(text: str) -> str:
    chunks: list[str] = []
    buf: list[str] = []
    for char in text.strip():
        if char.isalnum():
            buf.append(char)
        elif buf:
            chunks.append("".join(buf))
            buf.clear()
    if buf:
        chunks.append("".join(buf))
    return "-".join(chunks)


def first_atx_heading(markdown: str) -> str | None:
    text = (markdown or "").replace("\r\n", "\n").replace("\r", "\n")
    fence: tuple[str, int] | None = None
    for line in text.split("\n"):
        stripped = line.strip()
        if fence is not None:
            closer = re.fullmatch(r"(`{3,}|~{3,})", stripped)
            if closer:
                marker = closer.group(1)
                if marker[0] == fence[0] and len(marker) >= fence[1]:
                    fence = None
            continue
        opener = re.match(r"^(`{3,}|~{3,})", stripped)
        if opener:
            marker = opener.group(1)
            fence = (marker[0], len(marker))
            continue
        heading = re.match(r"^#{1,6}[ \t]+(.+?)\s*$", line)
        if heading:
            return heading.group(1).strip()
    return None


def _script_on_path() -> None:
    script = str(project_root() / "script")
    if script not in sys.path:
        sys.path.insert(0, script)


def render_html_document(text, *, base_dir, insertions, title, direction, root=None) -> str:
    """Return standalone HTML. Write nothing."""
    if direction not in _DIRECTIONS:
        raise DocumentRequestError("direction must be auto, rtl, or ltr")
    if insertions is not None and not isinstance(insertions, list):
        raise DocumentRequestError("insertions must be a list")
    _script_on_path()
    import html_renderer
    import visuals

    mode = "creative" if insertions else "hardcoded"
    effective = title.strip() if isinstance(title, str) and title.strip() else None
    force_dir = None if direction == "auto" else direction
    jail_root = Path(root if root is not None else base_dir).resolve()
    real_embed_local = visuals._embed_local

    def embed_inside_project(src, image_base_dir):
        if not src or src.lower().startswith(("http://", "https://", "//")):
            return src
        candidate = Path(src)
        if not candidate.is_absolute():
            candidate = Path(image_base_dir) / candidate if image_base_dir is not None else jail_root / candidate
        try:
            resolve_inside(jail_root, str(candidate))
        except PathRejected as exc:
            raise DocumentRequestError(str(exc)) from exc
        return real_embed_local(src, image_base_dir)

    visuals._embed_local = embed_inside_project
    try:
        return html_renderer.markdown_to_html_document(
            text,
            title=effective,
            mode=mode,
            insertions=None if mode == "hardcoded" else insertions,
            base_dir=base_dir,
            force_dir=force_dir,
        )
    finally:
        visuals._embed_local = real_embed_local


def _export_docx(html_path: Path, docx_path: Path) -> None:
    _script_on_path()
    import docx_exporter

    docx_exporter.export_html_to_docx(html_path, docx_path)


def _export_pdf(html_path: Path, pdf_path: Path) -> None:
    _script_on_path()
    import pdf_exporter

    pdf_exporter.export_html_to_pdf(html_path, pdf_path)


def pdf_engine_available() -> bool:
    _script_on_path()
    import pdf_exporter

    if pdf_exporter._find_chromium_executable():
        return True
    try:
        import weasyprint  # type: ignore[import-untyped]
    except (ImportError, OSError):
        return False
    return weasyprint is not None


def _validate(root, *, doc_format, markdown, source_path, want_markdown, direction, output_path) -> None:
    if direction not in _DIRECTIONS:
        raise DocumentRequestError("direction must be auto, rtl, or ltr")
    if want_markdown:
        if source_path is not None or markdown is None:
            raise DocumentRequestError("this tool takes markdown and not source_path")
    elif markdown is not None or source_path is None:
        raise DocumentRequestError("this tool takes source_path and not markdown")
    base = Path(root).resolve()
    if source_path is not None:
        try:
            source = resolve_inside(base, source_path)
        except PathRejected as exc:
            raise DocumentRequestError(str(exc)) from exc
        if source.suffix != ".md":
            raise DocumentRequestError("source path must end in .md")
        if not source.is_file():
            raise DocumentRequestError("source Markdown file was not found")
    if output_path is not None:
        try:
            dest = resolve_inside(base, output_path)
        except PathRejected as exc:
            raise DocumentRequestError(str(exc)) from exc
        if dest.suffix != _SUFFIX[doc_format]:
            raise DocumentRequestError(f"output path must end in {_SUFFIX[doc_format]}")


def _resolve_destination(root: Path, candidate: Path) -> Path:
    try:
        return resolve_inside(root, str(candidate))
    except PathRejected as exc:
        raise DocumentRequestError(str(exc)) from exc


def _destination(root, doc_format, source, text, title, output_path) -> Path:
    suffix = _SUFFIX[doc_format]
    if output_path is not None:
        candidate = Path(output_path)
    elif source is not None:
        candidate = source.with_suffix(suffix)
    else:
        slug = slug_from_text(title) if isinstance(title, str) and title.strip() else ""
        if not slug:
            heading = first_atx_heading(text)
            slug = slug_from_text(heading) if heading else ""
        if not slug:
            slug = "document"
        candidate = root / "Documents" / f"{slug}{suffix}"
    return _resolve_destination(root, candidate)


def _markdown_image_sources(text: str):
    fence: tuple[str, int] | None = None
    renderable_lines: list[str] = []
    for line in text.split("\n"):
        stripped = line.lstrip()
        if fence is not None:
            closer = re.fullmatch(r"(`{3,}|~{3,})\s*", stripped)
            if closer:
                marker = closer.group(1)
                if marker[0] == fence[0] and len(marker) >= fence[1]:
                    fence = None
            continue
        opener = re.match(r"^(`{3,}|~{3,})", stripped)
        if opener:
            marker = opener.group(1)
            fence = (marker[0], len(marker))
            continue
        renderable_lines.append(line)
    for match in _MARKDOWN_IMAGE_RE.finditer("\n".join(renderable_lines)):
        src = match.group("src").strip()
        if len(src) >= 2 and src[0] == "<" and src[-1] == ">":
            src = src[1:-1].strip()
        yield src


def _validate_local_image(root: Path, base_dir: Path, src: str) -> None:
    if not src or src.lower().startswith(("http://", "https://", "//")):
        return
    candidate = Path(src)
    if not candidate.is_absolute():
        candidate = base_dir / candidate
    try:
        resolve_inside(root, str(candidate))
    except PathRejected as exc:
        raise DocumentRequestError(str(exc)) from exc


def _validate_image_paths(root: Path, text: str, base_dir: Path, insertions) -> None:
    for src in _markdown_image_sources(text):
        _validate_local_image(root, base_dir, src)
    if insertions is None:
        return
    for item in insertions:
        if not isinstance(item, dict) or item.get("kind") != "image":
            continue
        spec = item.get("image")
        if not isinstance(spec, dict):
            continue
        src = spec.get("src")
        if isinstance(src, str):
            _validate_local_image(root, base_dir, src)


def _publish(produced: Path, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    file_descriptor, staged_name = tempfile.mkstemp(
        prefix=f".{output.name}.",
        suffix=".partial",
        dir=output.parent,
    )
    staged = Path(staged_name)
    try:
        os.close(file_descriptor)
        shutil.copyfile(produced, staged)
        os.replace(staged, output)
    finally:
        if staged.exists():
            staged.unlink()


def _scrub(exc: Exception, tmp_dir: str) -> DocumentRequestError:
    message = str(exc).strip() or exc.__class__.__name__
    message = message.replace(tmp_dir, "")
    message = message.replace(str(Path(tmp_dir).resolve()), "")
    message = message.strip(" :")
    return DocumentRequestError(message or exc.__class__.__name__)


def _render(root, *, doc_format, markdown, source_path, want_markdown, insertions, title, direction, output_path):
    if insertions is not None and not isinstance(insertions, list):
        raise DocumentRequestError("insertions must be a list")
    _validate(
        root,
        doc_format=doc_format,
        markdown=markdown,
        source_path=source_path,
        want_markdown=want_markdown,
        direction=direction,
        output_path=output_path,
    )
    base = Path(root).resolve()
    if source_path is not None:
        source = resolve_inside(base, source_path)
        text = source.read_text(encoding="utf-8")
        base_dir = source.parent
    else:
        source = None
        text = markdown
        base_dir = base
    dest = _destination(base, doc_format, source, text, title, output_path)
    _validate_image_paths(base, text, base_dir, insertions)
    tmp = tempfile.TemporaryDirectory(prefix="vaad-doc-")
    try:
        html_path = Path(tmp.name) / "document.html"
        html_path.write_text(
            render_html_document(
                text,
                base_dir=base_dir,
                insertions=insertions,
                title=title,
                direction=direction,
                root=base,
            ),
            encoding="utf-8",
        )
        produced = Path(tmp.name) / f"document{ _SUFFIX[doc_format]}"
        if doc_format == "docx":
            _export_docx(html_path, produced)
        else:
            _export_pdf(html_path, produced)
        if not produced.is_file() or produced.stat().st_size == 0:
            raise DocumentRequestError("converter wrote an empty file")
        _publish(produced, dest)
    except DocumentRequestError:
        raise
    except Exception as exc:
        raise _scrub(exc, tmp.name) from exc
    finally:
        tmp.cleanup()
    return {"format": doc_format, "output": dest.relative_to(base).as_posix()}


def docu_create_pdf(root, *, markdown=None, source_path=None, insertions=None, title=None, direction="auto", output_path=None):
    return _render(root, doc_format="pdf", markdown=markdown, source_path=source_path, want_markdown=True, insertions=insertions, title=title, direction=direction, output_path=output_path)


def docu_convert_pdf(root, *, markdown=None, source_path=None, insertions=None, title=None, direction="auto", output_path=None):
    return _render(root, doc_format="pdf", markdown=markdown, source_path=source_path, want_markdown=False, insertions=insertions, title=title, direction=direction, output_path=output_path)


def docu_create_wrd(root, *, markdown=None, source_path=None, insertions=None, title=None, direction="auto", output_path=None):
    return _render(root, doc_format="docx", markdown=markdown, source_path=source_path, want_markdown=True, insertions=insertions, title=title, direction=direction, output_path=output_path)


def docu_convert_wrd(root, *, markdown=None, source_path=None, insertions=None, title=None, direction="auto", output_path=None):
    return _render(root, doc_format="docx", markdown=markdown, source_path=source_path, want_markdown=False, insertions=insertions, title=title, direction=direction, output_path=output_path)
