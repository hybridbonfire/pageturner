import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "pageturner" / "scripts"))
import extract  # noqa: E402


class Markdown(unittest.TestCase):
    def test_splits_on_headings_and_keeps_line_numbers(self):
        text = "# Title\nintro\n\n## One\nfirst\n```\n# not a heading\n```\n## Two\nsecond\n"
        sections = extract.from_markdown(text)
        self.assertEqual([s[0] for s in sections], ["Title", "One", "Two"])
        self.assertEqual(sections[1][2], "line 4")
        self.assertIn("# not a heading", sections[1][1])

    def test_demo_source(self):
        sections = extract.extract(ROOT / "examples" / "user-interviews" / "source.md")
        self.assertIn("Why interviews mislead", [s[0] for s in sections])


class Html(unittest.TestCase):
    def test_headings_lists_and_skipped_tags(self):
        markup = "<h1>A</h1><p>one</p><script>bad()</script><h2>B</h2><ul><li>x</li><li>y</li></ul>"
        sections = extract.from_html(markup)
        self.assertEqual([s[0] for s in sections], ["A", "B"])
        self.assertNotIn("bad()", "".join(s[1] for s in sections))
        self.assertIn("- x", sections[1][1])


def _epub():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("META-INF/container.xml",
                   '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
                   '<rootfile full-path="OEBPS/book.opf"/></rootfiles></container>')
        z.writestr("OEBPS/book.opf",
                   '<package xmlns="http://www.idpf.org/2007/opf"><manifest>'
                   '<item id="c1" href="ch1.xhtml"/><item id="c2" href="ch2.xhtml"/></manifest>'
                   '<spine><itemref idref="c2"/><itemref idref="c1"/></spine></package>')
        z.writestr("OEBPS/ch1.xhtml", "<html><body><h1>First file</h1><p>alpha</p></body></html>")
        z.writestr("OEBPS/ch2.xhtml", "<html><body><h1>Second file</h1><p>beta</p></body></html>")
    return buf.getvalue()


def _docx():
    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    def para(text, style=None):
        props = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
        return f"<w:p>{props}<w:r><w:t>{text}</w:t></w:r></w:p>"
    body = para("Intro text") + para("Policy", "Heading1") + para("Rule one") + para("Rule two")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", f"<w:document {w}><w:body>{body}</w:body></w:document>")
    return buf.getvalue()


class Packages(unittest.TestCase):
    def write(self, name, data):
        path = Path(self.tmp.name) / name
        path.write_bytes(data)
        return path

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_epub_follows_spine_order(self):
        sections = extract.extract(self.write("b.epub", _epub()))
        self.assertEqual([s[0] for s in sections], ["Second file", "First file"])
        self.assertEqual(sections[0][2], "ch2.xhtml")

    def test_docx_splits_on_heading_styles(self):
        sections = extract.extract(self.write("d.docx", _docx()))
        self.assertEqual([s[0] for s in sections], ["", "Policy"])
        self.assertIn("Rule two", sections[1][1])

    def test_render_marks_sections(self):
        text = extract.render([("One", "body", "p. 1")], "x.pdf")
        self.assertIn("=== [1] One | p. 1 ===", text)


class PlainText(unittest.TestCase):
    def test_chunks_long_text_at_blank_lines(self):
        text = ("word " * 700 + "\n\n") * 4
        sections = extract.from_text(text, words_per_section=1200)
        self.assertEqual(len(sections), 2)
        self.assertTrue(sections[0][2].startswith("lines 1-"))


if __name__ == "__main__":
    unittest.main()
