"""In-process tests for the docu plugin. They do not start an MCP session."""

from __future__ import annotations

import base64
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from paths import PathRejected, project_root, resolve_inside
from render import (
    DocumentRequestError,
    docu_convert_pdf,
    docu_convert_wrd,
    docu_create_pdf,
    docu_create_wrd,
    render_html_document,
)


class TestPaths(unittest.TestCase):
    def test_relative_path_inside_root_is_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            target = root / "notes" / "a.md"
            target.parent.mkdir()
            target.write_text("x", encoding="utf-8")
            self.assertEqual(resolve_inside(root, "notes/a.md"), target.resolve())

    def test_parent_escape_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            with self.assertRaisesRegex(PathRejected, "outside the project"):
                resolve_inside(Path(raw), "../outside.md")

    def test_absolute_path_outside_root_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            with self.assertRaisesRegex(PathRejected, "outside the project"):
                resolve_inside(Path(raw), "/etc/passwd")

    def test_symlink_outside_root_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw_root, tempfile.TemporaryDirectory() as raw_out:
            root = Path(raw_root)
            outside = Path(raw_out) / "secret.md"
            outside.write_text("nope", encoding="utf-8")
            link = root / "escape.md"
            link.symlink_to(outside)
            with self.assertRaises(PathRejected):
                resolve_inside(root, "escape.md")

    def test_docu_project_must_contain_script(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            with mock.patch.dict(os.environ, {"DOCU_PROJECT": raw}):
                with self.assertRaisesRegex(PathRejected, "script/html_renderer.py"):
                    project_root()

    def test_cwd_is_used_when_docu_project_is_empty(self) -> None:
        repo = Path(__file__).resolve().parent.parent
        with mock.patch.dict(os.environ, {"DOCU_PROJECT": ""}):
            with mock.patch("paths.Path.cwd", return_value=repo):
                self.assertEqual(project_root(), repo.resolve())


class TestValidation(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "note.md").write_text("# Note\n", encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _names(self) -> set[str]:
        return {path.name for path in self.root.rglob("*") if path.is_file()}

    def test_create_rejects_source_path(self) -> None:
        before = self._names()
        with self.assertRaisesRegex(DocumentRequestError, "markdown and not source_path"):
            docu_create_wrd(self.root, markdown="# T\n", source_path="note.md")
        self.assertEqual(self._names(), before)

    def test_convert_requires_source_path(self) -> None:
        before = self._names()
        with self.assertRaisesRegex(DocumentRequestError, "source_path and not markdown"):
            docu_convert_pdf(self.root, markdown="# T\n")
        self.assertEqual(self._names(), before)

    def test_bad_direction_writes_nothing(self) -> None:
        before = self._names()
        with self.assertRaisesRegex(DocumentRequestError, "direction must be"):
            docu_create_pdf(self.root, markdown="hi", direction="sideways")
        self.assertEqual(self._names(), before)

    def test_missing_file_writes_nothing(self) -> None:
        before = self._names()
        with self.assertRaisesRegex(DocumentRequestError, "not found"):
            docu_convert_wrd(self.root, source_path="missing.md")
        self.assertEqual(self._names(), before)

    def test_wrong_suffix_writes_nothing(self) -> None:
        before = self._names()
        with self.assertRaisesRegex(DocumentRequestError, r"\.docx"):
            docu_create_wrd(self.root, markdown="hi", output_path="out/file.pdf")
        self.assertEqual(self._names(), before)
        self.assertFalse((self.root / "out").exists())

    def test_output_outside_project_writes_nothing(self) -> None:
        before = self._names()
        with self.assertRaises(DocumentRequestError):
            docu_create_pdf(self.root, markdown="hi", output_path="../escape.pdf")
        self.assertEqual(self._names(), before)


_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDAT\x08\xd7c\xf8\xcf"
    b"\xc0\x00\x00\x00\x03\x00\x01\x00\x05\xfe\x02\xfe\x00\x00\x00\x00IEND"
    b"\xaeB`\x82"
)


class TestWord(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self._env = mock.patch.dict(
            os.environ,
            {"DOCU_PROJECT": str(Path(__file__).resolve().parent.parent)},
        )
        self._env.start()

    def tearDown(self) -> None:
        self._env.stop()
        self._tmp.cleanup()

    def _files(self) -> set[str]:
        return {
            path.relative_to(self.root).as_posix()
            for path in self.root.rglob("*")
            if path.is_file()
        }

    def _assert_outside_image_not_embedded(self, markdown: str, outside: Path) -> None:
        captured_html = render_html_document(
            markdown,
            base_dir=self.root,
            insertions=None,
            title=None,
            direction="auto",
            root=self.root,
        )
        encoded = base64.b64encode(outside.read_bytes()).decode("ascii")
        self.assertNotIn(encoded, captured_html)
        self.assertIn("missing-asset", captured_html)

    def test_convert_writes_only_docx(self) -> None:
        notes = self.root / "notes"
        notes.mkdir()
        (notes / "a.md").write_text("# Hello\n\n![dot](dot.png)\n", encoding="utf-8")
        (notes / "dot.png").write_bytes(_PNG)
        result = docu_convert_wrd(self.root, source_path="notes/a.md")
        self.assertEqual(result, {"format": "docx", "output": "notes/a.docx"})
        data = (notes / "a.docx").read_bytes()
        self.assertTrue(data.startswith(b"PK"))
        self.assertEqual(self._files(), {"notes/a.md", "notes/dot.png", "notes/a.docx"})

    def test_create_embeds_a_project_image_and_uses_the_title_slug(self) -> None:
        (self.root / "dot.png").write_bytes(_PNG)
        result = docu_create_wrd(
            self.root,
            markdown="![dot](dot.png)\n",
            title="Quarterly Report",
        )
        self.assertEqual(result["output"], "Documents/Quarterly-Report.docx")
        self.assertEqual(
            self._files(),
            {"dot.png", "Documents/Quarterly-Report.docx"},
        )

    def test_create_rejects_documents_symlink_outside_project(self) -> None:
        with tempfile.TemporaryDirectory() as raw_outside:
            outside = Path(raw_outside)
            (self.root / "Documents").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(DocumentRequestError):
                docu_create_wrd(self.root, markdown="# Secret\n")
            self.assertEqual(list(outside.iterdir()), [])

    def test_create_rejects_markdown_images_outside_project(self) -> None:
        with tempfile.TemporaryDirectory() as raw_outside:
            outside = Path(raw_outside) / "secret.png"
            outside.write_bytes(_PNG)
            sources = (str(outside), os.path.relpath(outside, self.root))
            for source in sources:
                with self.subTest(source=source):
                    with self.assertRaises(DocumentRequestError):
                        docu_create_wrd(
                            self.root,
                            markdown=f"![secret](<{source}>)\n",
                        )
                    self.assertEqual(self._files(), set())

    def test_backtick_alt_cannot_embed_an_outside_image(self) -> None:
        with tempfile.TemporaryDirectory() as raw_outside:
            outside = Path(raw_outside) / "secret.png"
            outside.write_bytes(_PNG + b"DOCU_OUTSIDE_IMAGE_MARKER")
            self._assert_outside_image_not_embedded(
                f"![alt`](<{outside}>)`\n",
                outside,
            )

    def test_unicode_line_separator_cannot_hide_an_outside_image(self) -> None:
        with tempfile.TemporaryDirectory() as raw_outside:
            outside = Path(raw_outside) / "secret.png"
            outside.write_bytes(_PNG + b"DOCU_OUTSIDE_IMAGE_MARKER")
            self._assert_outside_image_not_embedded(
                f"paragraph\u2028```\n![secret](<{outside}>)\n",
                outside,
            )

    def test_form_feed_cannot_hide_an_outside_image(self) -> None:
        with tempfile.TemporaryDirectory() as raw_outside:
            outside = Path(raw_outside) / "secret.png"
            outside.write_bytes(_PNG + b"DOCU_OUTSIDE_IMAGE_MARKER")
            self._assert_outside_image_not_embedded(
                f"paragraph\f```\n![secret](<{outside}>)\n",
                outside,
            )

    def test_create_rejects_insertion_images_outside_project(self) -> None:
        with tempfile.TemporaryDirectory() as raw_outside:
            outside = Path(raw_outside) / "secret.png"
            outside.write_bytes(_PNG)
            with self.assertRaises(DocumentRequestError):
                docu_create_wrd(
                    self.root,
                    markdown="# Report\n\n{{insert:secret}}\n",
                    insertions=[
                        {
                            "kind": "image",
                            "anchor": "secret",
                            "image": {"src": str(outside)},
                        }
                    ],
                )
            self.assertEqual(self._files(), set())

    def test_create_allows_protocol_relative_markdown_image(self) -> None:
        result = docu_create_wrd(
            self.root,
            markdown="![remote](//example.com/image.png)\n",
        )
        self.assertEqual(
            result,
            {"format": "docx", "output": "Documents/document.docx"},
        )
        self.assertTrue((self.root / "Documents" / "document.docx").is_file())

    def test_image_literal_stays_inside_longer_fence(self) -> None:
        with tempfile.TemporaryDirectory() as raw_outside:
            outside = Path(raw_outside) / "secret.png"
            outside.write_bytes(_PNG)
            result = docu_create_wrd(
                self.root,
                markdown=f"````\n```\n![secret](<{outside}>)\n````\n",
            )
            self.assertEqual(
                result,
                {"format": "docx", "output": "Documents/document.docx"},
            )

    def test_heading_stays_inside_longer_fence(self) -> None:
        result = docu_create_wrd(
            self.root,
            markdown="````\n```\n# Secret\n````\n",
        )
        self.assertEqual(
            result,
            {"format": "docx", "output": "Documents/document.docx"},
        )

    def test_existing_sibling_html_is_unchanged(self) -> None:
        (self.root / "note.md").write_text("# Hello\n\nBody\n", encoding="utf-8")
        sibling = self.root / "note.html"
        sibling.write_bytes(b"KEEP")
        docu_convert_wrd(self.root, source_path="note.md")
        self.assertEqual(sibling.read_bytes(), b"KEEP")

    def test_existing_partial_sibling_is_unchanged(self) -> None:
        (self.root / "note.md").write_text("# Hello\n\nBody\n", encoding="utf-8")
        partial = self.root / ".note.docx.partial"
        partial.write_bytes(b"KEEP")
        docu_convert_wrd(self.root, source_path="note.md")
        self.assertEqual(partial.read_bytes(), b"KEEP")

    def test_failed_export_leaves_the_previous_file(self) -> None:
        (self.root / "note.md").write_text("# Hello\n\nBody\n", encoding="utf-8")
        previous = self.root / "note.docx"
        previous.write_bytes(b"OLD")
        before = self._files()

        def boom(html_path: Path, docx_path: Path) -> None:
            raise RuntimeError(f"export failed at {html_path}")

        with mock.patch("render._export_docx", side_effect=boom):
            with self.assertRaises(DocumentRequestError) as caught:
                docu_convert_wrd(self.root, source_path="note.md")
        self.assertNotIn("vaad-doc-", str(caught.exception))
        self.assertEqual(previous.read_bytes(), b"OLD")
        self.assertEqual(self._files(), before)
        self.assertFalse(list(self.root.rglob("*.partial")))

    def test_hebrew_html_is_rtl_and_empty_title_is_document(self) -> None:
        from render import render_html_document

        html = render_html_document(
            "# שלום\n\nשלום עולם\n",
            base_dir=self.root,
            insertions=None,
            title=None,
            direction="auto",
        )
        self.assertIn('dir="rtl"', html)
        empty = render_html_document(
            "",
            base_dir=self.root,
            insertions=None,
            title=None,
            direction="auto",
        )
        self.assertIn("<title>Document</title>", empty)
        self.assertEqual(self._files(), set())

    def test_chart_insertion_is_in_the_html(self) -> None:
        from render import render_html_document

        html = render_html_document(
            "# Sales\n\nText\n",
            base_dir=self.root,
            insertions=[
                {
                    "kind": "chart",
                    "anchor": "Sales",
                    "position": "after",
                    "chart": {
                        "type": "bar",
                        "labels": ["A"],
                        "datasets": [{"name": "n", "values": [1]}],
                    },
                }
            ],
            title=None,
            direction="auto",
        )
        self.assertIn("<svg", html)
        self.assertLess(html.index(">Sales<"), html.index("<svg"))
        bad = render_html_document(
            "# T\n\n{{insert:slot}}\n",
            base_dir=self.root,
            insertions=[{"kind": "nope", "anchor": "slot"}],
            title=None,
            direction="auto",
        )
        self.assertIn("unknown kind", bad)

class TestPdf(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self._env = mock.patch.dict(
            os.environ,
            {"DOCU_PROJECT": str(Path(__file__).resolve().parent.parent)},
        )
        self._env.start()

    def tearDown(self) -> None:
        self._env.stop()
        self._tmp.cleanup()

    def _files(self) -> set[str]:
        return {
            path.relative_to(self.root).as_posix()
            for path in self.root.rglob("*")
            if path.is_file()
        }

    def test_convert_writes_only_pdf_when_an_engine_exists(self) -> None:
        from render import pdf_engine_available

        if not pdf_engine_available():
            self.skipTest("Chromium and WeasyPrint are unavailable")
        (self.root / "note.md").write_text("# Hello\n\nBody\n", encoding="utf-8")
        result = docu_convert_pdf(self.root, source_path="note.md")
        self.assertEqual(result, {"format": "pdf", "output": "note.pdf"})
        self.assertTrue((self.root / "note.pdf").read_bytes().startswith(b"%PDF-"))
        self.assertEqual(self._files(), {"note.md", "note.pdf"})

    def test_create_pdf_uses_the_document_slug(self) -> None:
        from render import pdf_engine_available

        if not pdf_engine_available():
            self.skipTest("Chromium and WeasyPrint are unavailable")
        result = docu_create_pdf(self.root, markdown="# Report\n\nBody\n")
        self.assertEqual(result, {"format": "pdf", "output": "Documents/Report.pdf"})
        self.assertEqual(self._files(), {"Documents/Report.pdf"})


class TestServer(unittest.TestCase):
    def test_wrapper_uses_project_root(self) -> None:
        import server

        repo = Path(__file__).resolve().parent.parent
        with mock.patch.dict(os.environ, {"DOCU_PROJECT": str(repo)}):
            with mock.patch("server.docu_create_wrd_render", return_value={"format": "docx", "output": "a.docx"}) as call:
                result = server.docu_create_wrd(markdown="# T\n")
        self.assertEqual(result["output"], "a.docx")
        self.assertEqual(call.call_args.args[0], repo.resolve())
        self.assertEqual(call.call_args.kwargs["markdown"], "# T\n")

    def test_plugin_files_name_the_four_skills(self) -> None:
        root = Path(__file__).resolve().parent
        manifest = (root / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8")
        self.assertIn('"name": "docu"', manifest)
        self.assertIn("DOCU_PROJECT", manifest)
        agent = (root / "agents" / "docu.md").read_text(encoding="utf-8")
        self.assertIn("name: docu", agent)
        for skill in (
            "docu-create-pdf",
            "docu-convert-pdf",
            "docu-create-wrd",
            "docu-convert-wrd",
        ):
            text = (root / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn(f"name: {skill}", text)
            tool = skill.replace("-", "_")
            self.assertIn(tool, text)


if __name__ == "__main__":
    unittest.main()
