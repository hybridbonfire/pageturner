"""Extract readable text from a document, split into located sections.

Usage:
  python extract.py SOURCE [-o OUT.txt]

SOURCE can be .pdf, .epub, .docx, .html/.htm, .md/.markdown or .txt.
Output is plain text. Each section starts with a marker line:

  === [3] Section title | location ===

The location (page, chapter file, heading line) is what the guide's
"source" field should cite. Warnings go to stderr.

Needs Python 3.8+. PDFs also need either the `pdftotext` command (poppler)
or the `pypdf` package. Nothing is written to disk except OUT.
"""
import argparse
import re
import shutil
import subprocess
import sys
import zipfile
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree

SKIP_TAGS = {"script", "style", "head", "nav", "svg"}
HEADINGS = {"h1": 1, "h2": 2, "h3": 3}
BLOCKS = {"p", "div", "li", "tr", "br", "dt", "dd", "blockquote", "figcaption", "table", "section", "article"}


class _HTMLText(HTMLParser):
    """Collect (level, title, text) sections from HTML, splitting at h1 to h3."""

    def __init__(self, max_level):
        super().__init__(convert_charrefs=True)
        self.max_level = max_level
        self.sections = [[0, "", []]]
        self.skip = 0
        self.in_head = None
        self.in_pre = 0
        self.head_text = []

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self.skip += 1
        elif tag in HEADINGS and HEADINGS[tag] <= self.max_level and not self.skip:
            self.in_head = HEADINGS[tag]
            self.head_text = []
        elif tag == "pre":
            self.in_pre += 1
            self._add("\n```\n")
        elif tag in BLOCKS:
            self._add("\n")
        if tag == "li":
            self._add("- ")
        if tag in ("td", "th"):
            self._add(" | ")

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS:
            self.skip = max(0, self.skip - 1)
        elif tag in HEADINGS and self.in_head is not None and HEADINGS[tag] == self.in_head:
            title = " ".join("".join(self.head_text).split())
            self.sections.append([self.in_head, title, []])
            self.in_head = None
        elif tag == "pre":
            self.in_pre = max(0, self.in_pre - 1)
            self._add("\n```\n")

    def handle_data(self, data):
        if self.skip:
            return
        if self.in_head is not None:
            self.head_text.append(data)
        else:
            self._add(data)

    def _add(self, text):
        self.sections[-1][2].append(text)

    def result(self):
        out = []
        for level, title, parts in self.sections:
            text = _tidy("".join(parts))
            if title or text:
                out.append((title, text))
        return out


def _tidy(text):
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def from_html(markup, max_level=3):
    parser = _HTMLText(max_level)
    parser.feed(markup)
    parser.close()
    return parser.result()


def from_markdown(text, max_level=3):
    sections, title, start, lines = [], "", 1, []
    in_code = False
    for number, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_code = not in_code
        match = None if in_code else re.match(r"^(#{1,%d})\s+(.+?)\s*#*\s*$" % max_level, line)
        if match:
            if title or "".join(lines).strip():
                sections.append((title, "\n".join(lines).strip(), f"line {start}"))
            title, start, lines = match.group(2), number, []
        else:
            lines.append(line)
    if title or "".join(lines).strip():
        sections.append((title, "\n".join(lines).strip(), f"line {start}"))
    return sections


def from_text(text, words_per_section=1200):
    sections, chunk, count, start = [], [], 0, 1
    lines = text.splitlines()
    for number, line in enumerate(lines, 1):
        chunk.append(line)
        count += len(line.split())
        if count >= words_per_section and not line.strip():
            sections.append(("", "\n".join(chunk).strip(), f"lines {start}-{number}"))
            chunk, count, start = [], 0, number + 1
    if "".join(chunk).strip():
        sections.append(("", "\n".join(chunk).strip(), f"lines {start}-{len(lines)}"))
    return sections


def from_epub(path, max_level=3):
    sections = []
    with zipfile.ZipFile(path) as book:
        names = set(book.namelist())
        container = ElementTree.fromstring(book.read("META-INF/container.xml"))
        rootfile = next(el.get("full-path") for el in container.iter() if el.tag.endswith("rootfile"))
        opf = ElementTree.fromstring(book.read(rootfile))
        base = PurePosixPath(rootfile).parent
        manifest = {el.get("id"): el.get("href") for el in opf.iter() if el.tag.endswith("}item") or el.tag == "item"}
        spine = [el.get("idref") for el in opf.iter() if el.tag.endswith("itemref") or el.tag == "itemref"]
        for idref in spine:
            href = manifest.get(idref)
            if not href:
                continue
            name = str(base / href.split("#")[0]) if str(base) != "." else href.split("#")[0]
            if name not in names:
                continue
            markup = book.read(name).decode("utf-8", errors="replace")
            for title, text in from_html(markup, max_level):
                sections.append((title, text, PurePosixPath(name).name))
    return sections


def from_docx(path):
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(path) as doc:
        root = ElementTree.fromstring(doc.read("word/document.xml"))
    sections, title, lines, number, start = [], "", [], 0, 1
    for para in root.iter(ns + "p"):
        number += 1
        style = para.find(f"{ns}pPr/{ns}pStyle")
        style = style.get(ns + "val", "") if style is not None else ""
        text = "".join(node.text or "" for node in para.iter(ns + "t")).strip()
        if re.match(r"(?i)^(heading[123]|title)$", style) and text:
            if title or lines:
                sections.append((title, "\n".join(lines).strip(), f"paragraph {start}"))
            title, lines, start = text, [], number
        elif text:
            if not title and not lines:
                start = number
            lines.append(text)
    if title or lines:
        sections.append((title, "\n".join(lines).strip(), f"paragraph {start}"))
    return sections


def from_pdf(path):
    pages = None
    if shutil.which("pdftotext"):
        run = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"],
                             capture_output=True, check=False)
        if run.returncode == 0:
            pages = run.stdout.decode("utf-8", errors="replace").split("\f")
    if pages is None:
        try:
            from pypdf import PdfReader
        except ImportError:
            raise SystemExit("Reading PDFs needs the pdftotext command (poppler) or `pip install pypdf`.")
        pages = [page.extract_text() or "" for page in PdfReader(str(path)).pages]
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    empty = [str(i) for i, page in enumerate(pages, 1) if len(page.strip()) < 20]
    if empty:
        shown = ", ".join(empty[:15]) + (" ..." if len(empty) > 15 else "")
        print(f"warning: {len(empty)} page(s) have little or no text and may be scanned images (OCR needed): {shown}",
              file=sys.stderr)
    return [("", _tidy(page), f"PDF p. {i}") for i, page in enumerate(pages, 1) if page.strip()]


def extract(path, max_level=3):
    path = Path(path)
    kind = path.suffix.lower()
    if kind == ".pdf":
        return from_pdf(path)
    if kind == ".epub":
        return from_epub(path, max_level)
    if kind == ".docx":
        return from_docx(path)
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    if kind in (".html", ".htm", ".xhtml"):
        return [(title, body, "") for title, body in from_html(text, max_level)]
    if kind in (".md", ".markdown"):
        return from_markdown(text, max_level)
    return from_text(text)


def render(sections, source):
    words = sum(len(text.split()) for _, text, _ in sections)
    out = [f"# SOURCE: {Path(source).name} ({len(sections)} sections, {words:,} words)", ""]
    for number, (title, text, location) in enumerate(sections, 1):
        label = " | ".join(part for part in (title or "(untitled)", location) if part)
        out += [f"=== [{number}] {label} ===", text, ""]
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Extract located text sections from a document.")
    parser.add_argument("source", type=Path)
    parser.add_argument("-o", "--output", type=Path, help="write here instead of stdout")
    parser.add_argument("--level", type=int, default=3, choices=(1, 2, 3),
                        help="deepest heading level that starts a new section (default 3)")
    args = parser.parse_args(argv)
    if not args.source.is_file():
        parser.error(f"{args.source} is not a file")
    try:
        sections = extract(args.source, args.level)
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, StopIteration) as error:
        print(f"Could not read {args.source}: {error}", file=sys.stderr)
        return 1
    text = render(sections, args.source)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
        print(f"Wrote {args.output} ({len(sections)} sections).", file=sys.stderr)
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
