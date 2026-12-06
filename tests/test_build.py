import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "pageturner" / "scripts"))
import build  # noqa: E402

DEMO = json.loads((ROOT / "examples" / "user-interviews" / "guide.json").read_text(encoding="utf-8"))


def guide(**changes):
    g = copy.deepcopy(DEMO)
    g.update(changes)
    return g


class Validate(unittest.TestCase):
    def test_demo_is_valid(self):
        self.assertEqual(build.validate(DEMO), [])

    def errors_for(self, g):
        return "\n".join(build.validate(g))

    def test_answer_index_out_of_range(self):
        g = guide()
        g["sections"][0]["case"]["answer"] = 9
        self.assertIn("sections[0].case.answer", self.errors_for(g))

    def test_duplicate_section_id(self):
        g = guide()
        g["sections"][1]["id"] = g["sections"][0]["id"]
        self.assertIn("duplicate id", self.errors_for(g))

    def test_bad_section_id(self):
        g = guide()
        g["sections"][0]["id"] = "Why Interviews"
        self.assertIn("sections[0].id", self.errors_for(g))

    def test_unknown_glossary_link(self):
        g = guide()
        g["sections"][0]["blocks"].append({"type": "p", "text": "See [[Nonexistent term]]."})
        self.assertIn("[[nonexistent term]] is not in the glossary", self.errors_for(g))

    def test_path_to_unknown_section(self):
        g = guide()
        g["paths"][0]["sections"].append("missing-section")
        self.assertIn("unknown section id 'missing-section'", self.errors_for(g))

    def test_table_width_mismatch(self):
        g = guide()
        g["sections"][0]["blocks"].append({"type": "table", "headers": ["A", "B"], "rows": [["only one"]]})
        self.assertIn("needs exactly 2 cells", self.errors_for(g))

    def test_unknown_block_type(self):
        g = guide()
        g["sections"][0]["blocks"].append({"type": "video", "text": "x"})
        self.assertIn(".type: use one of", self.errors_for(g))

    def test_needs_sections(self):
        self.assertIn("sections: needs at least one section", self.errors_for(guide(sections=[])))


class Build(unittest.TestCase):
    def test_embeds_guide_and_escapes_script_end(self):
        g = guide()
        g["sections"][0]["blocks"].append({"type": "p", "text": "Literal </script><script>alert(1)</script>"})
        page = build.build(g)
        self.assertNotIn("__GUIDE_DATA__", page)
        self.assertEqual(page.count("</script>"), 2)  # only the reader's own two script tags
        self.assertIn("\\u003c/script>", page)

    def test_fills_reading_minutes(self):
        g = guide()
        g["sections"][0].pop("minutes", None)
        page = build.build(g)
        start = page.index('id="guide-data">') + len('id="guide-data">')
        data = json.loads(page[start:page.index("</script>", start)])
        self.assertGreaterEqual(data["sections"][0]["minutes"], 1)

    def test_cli_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "g.json"
            out = Path(tmp) / "g.html"
            src.write_text(json.dumps(DEMO), encoding="utf-8")
            self.assertEqual(build.main([str(src), str(out)]), 0)
            self.assertEqual(build.main([str(src), str(out)]), 1)
            self.assertEqual(build.main([str(src), str(out), "--force"]), 0)

    def test_cli_reports_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "g.json"
            src.write_text(json.dumps({"title": "x", "sections": []}), encoding="utf-8")
            self.assertEqual(build.main([str(src), "--check"]), 1)


if __name__ == "__main__":
    unittest.main()
