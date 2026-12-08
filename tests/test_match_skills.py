import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "skill-matcher" / "scripts"))
import match_skills as m  # noqa: E402


def make(root: Path, name: str, desc_block: str):
    d = root / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(f"---\nname: {name}\n{desc_block}\n---\n# {name}\n", encoding="utf-8")


class Tests(unittest.TestCase):
    def test_frontmatter_folded_and_inline(self):
        fm = m.parse_frontmatter("---\nname: a\ndescription: >\n  line one\n  line two\nlicense: MIT\n---\nbody")
        self.assertEqual(fm["description"], "line one line two")
        self.assertEqual(fm["license"], "MIT")
        self.assertEqual(m.parse_frontmatter("---\nname: b\ndescription: \"quoted text\"\n---\n")["description"], "quoted text")

    def test_ranking_and_skip_dirs(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            make(root, "pdf-tool", "description: Fill, merge and split PDF documents and forms")
            make(root, "chart-maker", "description: Create bar and line charts from spreadsheet data")
            make(root / ".agents", "pdf-copy", "description: should be ignored PDF")
            skills = [s for p, src in m.walk_skills(root, "extra") if (s := m.read_skill(p, src))]
            self.assertEqual({s["name"] for s in skills}, {"pdf-tool", "chart-maker"})
            top = m.rank(skills, "merge these pdfs into one file")[0]
            self.assertEqual(top["name"], "pdf-tool")
            self.assertEqual(m.rank(skills, "zzzz qqqq"), [])


if __name__ == "__main__":
    unittest.main()
