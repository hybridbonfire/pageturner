"""Validate a pageturner guide (JSON) and build a single offline HTML file.

Usage:
  python build.py guide.json guide.html            build (refuses to overwrite)
  python build.py guide.json guide.html --force    build and overwrite
  python build.py guide.json --check               validate only

Needs Python 3.8+ and nothing else. The format is in references/guide-format.md.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
READER = HERE.parent / "assets" / "reader.html"
PLACEHOLDER = "__GUIDE_DATA__"
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
TERM = re.compile(r"\[\[([^\]|]+?)(?:\|([^\]]+?))?\]\]")
BLOCK_TYPES = ("p", "heading", "list", "table", "steps", "note")


def _text(errors, where, value, required=True):
    if value is None and not required:
        return
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{where}: needs non-empty text")


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def validate(guide):
    """Return a list of human-readable errors. An empty list means the guide is valid."""
    errors = []
    if not isinstance(guide, dict):
        return ["guide: must be a JSON object"]
    _text(errors, "title", guide.get("title"))
    for key in ("subtitle", "intro", "source"):
        _text(errors, key, guide.get(key), required=False)

    terms = set()
    glossary = guide.get("glossary", [])
    if not isinstance(glossary, list):
        errors.append("glossary: must be a list")
        glossary = []
    for i, entry in enumerate(glossary):
        where = f"glossary[{i}]"
        if not isinstance(entry, dict):
            errors.append(f"{where}: must be an object")
            continue
        _text(errors, f"{where}.term", entry.get("term"))
        _text(errors, f"{where}.definition", entry.get("definition"))
        term = str(entry.get("term", "")).strip().lower()
        if term in terms:
            errors.append(f"{where}.term: duplicate term {entry.get('term')!r}")
        terms.add(term)

    sections = guide.get("sections")
    if not isinstance(sections, list) or not sections:
        errors.append("sections: needs at least one section")
        sections = []
    ids = set()
    for i, section in enumerate(sections):
        where = f"sections[{i}]"
        if not isinstance(section, dict):
            errors.append(f"{where}: must be an object")
            continue
        sid = section.get("id")
        if not isinstance(sid, str) or not ID.match(sid):
            errors.append(f"{where}.id: use lowercase letters, digits and single hyphens, e.g. 'pick-a-metric'")
        elif sid in ids:
            errors.append(f"{where}.id: duplicate id {sid!r}")
        else:
            ids.add(sid)
        for key in ("title", "takeaway"):
            _text(errors, f"{where}.{key}", section.get(key))
        for key in ("part", "action", "source"):
            _text(errors, f"{where}.{key}", section.get(key), required=False)
        minutes = section.get("minutes")
        if minutes is not None and (type(minutes) is not int or minutes < 1):
            errors.append(f"{where}.minutes: must be a whole number of at least 1")
        blocks = section.get("blocks")
        if not isinstance(blocks, list):
            errors.append(f"{where}.blocks: must be a list (it can be empty)")
            blocks = []
        for j, block in enumerate(blocks):
            _block(errors, f"{where}.blocks[{j}]", block)
        if "case" in section:
            _case(errors, f"{where}.case", section["case"])
        if "worksheet" in section:
            sheet = section["worksheet"]
            if not isinstance(sheet, dict):
                errors.append(f"{where}.worksheet: must be an object")
            else:
                _text(errors, f"{where}.worksheet.prompt", sheet.get("prompt"))
                _text(errors, f"{where}.worksheet.template", sheet.get("template"), required=False)
        for text in _strings(section):
            for match in TERM.finditer(text):
                term = (match.group(2) or match.group(1)).strip().lower()
                if term not in terms:
                    errors.append(f"{where}: [[{term}]] is not in the glossary")

    paths = guide.get("paths", [])
    if not isinstance(paths, list):
        errors.append("paths: must be a list")
        paths = []
    path_ids = set()
    for i, path in enumerate(paths):
        where = f"paths[{i}]"
        if not isinstance(path, dict):
            errors.append(f"{where}: must be an object")
            continue
        pid = path.get("id")
        if not isinstance(pid, str) or not ID.match(pid) or pid in path_ids:
            errors.append(f"{where}.id: needs a unique id of lowercase letters, digits and hyphens")
        path_ids.add(pid)
        _text(errors, f"{where}.title", path.get("title"))
        _text(errors, f"{where}.description", path.get("description"), required=False)
        steps = path.get("sections")
        if not isinstance(steps, list) or not steps:
            errors.append(f"{where}.sections: list at least one section id")
            continue
        for sid in steps:
            if sid not in ids:
                errors.append(f"{where}.sections: unknown section id {sid!r}")
    return errors


def _block(errors, where, block):
    if not isinstance(block, dict) or block.get("type") not in BLOCK_TYPES:
        errors.append(f"{where}.type: use one of {', '.join(BLOCK_TYPES)}")
        return
    kind = block["type"]
    if kind in ("p", "heading", "note"):
        _text(errors, f"{where}.text", block.get("text"))
        if kind == "note":
            _text(errors, f"{where}.label", block.get("label"), required=False)
    elif kind == "list":
        items = block.get("items")
        if not isinstance(items, list) or not items:
            errors.append(f"{where}.items: needs at least one item")
        else:
            for k, item in enumerate(items):
                _text(errors, f"{where}.items[{k}]", item)
    elif kind == "steps":
        items = block.get("items")
        if not isinstance(items, list) or not items:
            errors.append(f"{where}.items: needs at least one step")
        else:
            for k, item in enumerate(items):
                if not isinstance(item, dict):
                    errors.append(f"{where}.items[{k}]: must be an object with title and text")
                    continue
                _text(errors, f"{where}.items[{k}].title", item.get("title"))
                _text(errors, f"{where}.items[{k}].text", item.get("text"))
    elif kind == "table":
        headers, rows = block.get("headers"), block.get("rows")
        if not isinstance(headers, list) or not headers:
            errors.append(f"{where}.headers: needs at least one header")
            return
        if not isinstance(rows, list) or not rows:
            errors.append(f"{where}.rows: needs at least one row")
            return
        for k, row in enumerate(rows):
            if not isinstance(row, list) or len(row) != len(headers):
                errors.append(f"{where}.rows[{k}]: needs exactly {len(headers)} cells to match the headers")


def _case(errors, where, case):
    if not isinstance(case, dict):
        errors.append(f"{where}: must be an object")
        return
    _text(errors, f"{where}.question", case.get("question"))
    choices = case.get("choices")
    if not isinstance(choices, list) or len(choices) < 2:
        errors.append(f"{where}.choices: needs at least two choices")
        return
    for k, choice in enumerate(choices):
        if not isinstance(choice, dict):
            errors.append(f"{where}.choices[{k}]: must be an object with text and feedback")
            continue
        _text(errors, f"{where}.choices[{k}].text", choice.get("text"))
        _text(errors, f"{where}.choices[{k}].feedback", choice.get("feedback"))
    answer = case.get("answer")
    if type(answer) is not int or not 0 <= answer < len(choices):
        errors.append(f"{where}.answer: must be the 0-based index of the right choice (0 to {len(choices) - 1})")


def with_minutes(guide):
    """Fill in reading minutes (200 words a minute) where the author left them out."""
    for section in guide["sections"]:
        if "minutes" not in section:
            words = sum(len(text.split()) for text in _strings(section))
            section["minutes"] = max(1, math.ceil(words / 200))
    return guide


def build(guide):
    errors = validate(guide)
    if errors:
        raise ValueError("\n".join(errors))
    data = json.dumps(with_minutes(guide), ensure_ascii=False, separators=(",", ":"))
    data = data.replace("<", "\\u003c")  # keeps "</script>" in the content from closing the tag
    reader = READER.read_text(encoding="utf-8")
    if reader.count(PLACEHOLDER) != 1:
        raise ValueError(f"{READER} must contain {PLACEHOLDER} exactly once")
    return reader.replace(PLACEHOLDER, data)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate a pageturner guide and build an offline HTML reader.")
    parser.add_argument("guide", type=Path, help="guide JSON file")
    parser.add_argument("output", type=Path, nargs="?", help="HTML file to write")
    parser.add_argument("--check", action="store_true", help="validate only")
    parser.add_argument("--force", action="store_true", help="overwrite an existing output file")
    args = parser.parse_args(argv)
    try:
        guide = json.loads(args.guide.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        print(f"Could not read {args.guide}: {error}", file=sys.stderr)
        return 1
    errors = validate(guide)
    if errors:
        print(f"{args.guide} has {len(errors)} problem(s):", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1
    if args.check:
        print(f"{args.guide} is valid: {len(guide['sections'])} sections.")
        return 0
    if args.output is None or args.output.suffix.lower() != ".html":
        parser.error("give an output path ending in .html, or use --check")
    if args.output.exists() and not args.force:
        print(f"{args.output} exists. Use --force to overwrite it.", file=sys.stderr)
        return 1
    page = build(guide)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(page, encoding="utf-8", newline="\n")
    print(f"Wrote {args.output} ({len(page) // 1024} KB, {len(guide['sections'])} sections).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
