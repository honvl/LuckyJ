"""Chapters 15 and 16 were rebuilt with Mikiri on 18 December: marks, notes and the leftover Mortal mentions."""
import re
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
PAGES = {"en": "honver.html", "ja": "honver-ja.html"}
MARKS = {"mortal-review": [f"fix-15-mikiri-{k}" for k in (1, 2, 3, 4)],
         "fold-later": [f"fix-16-mikiri-{k}" for k in (1, 2, 3)]}
KICKER = {"en": {"mortal-review": "Mikiri review", "fold-later": "Mikiri across your games"},
          "ja": {"mortal-review": "Mikiriの検討", "fold-later": "全対局のMikiri検討"}}


def section(html, sid):
    a = html.index(f'id="{sid}"')
    b = html.index("<section", a + 10) if "<section" in html[a + 10:] else len(html)
    return html[a:b]


class MikiriChapters(unittest.TestCase):
    def setUp(self):
        self.html = {k: (SITE / v).read_text(encoding="utf-8") for k, v in PAGES.items()}

    def test_marks_notes_and_kickers(self):
        for lang, html in self.html.items():
            for sid, marks in MARKS.items():
                s = section(html, sid)
                self.assertIn(f'<p class="guide-rebuilt" id="mikiri-{sid}">', s, (lang, sid))
                self.assertIn(KICKER[lang][sid], s, (lang, sid))
                for m in marks:
                    self.assertEqual(len(re.findall(rf'<mark id="{m}" class="guide-changed">', s)), 1, (lang, m))

    def test_mortal_only_in_notes_and_marks(self):
        for lang, html in self.html.items():
            for sid in MARKS:
                s = section(html, sid)
                s = re.sub(r'<p class="guide-rebuilt".*?</p>', "", s, flags=re.S)
                s = re.sub(r'<mark id="fix-1[56]-mikiri-\d" class="guide-changed">.*?</mark>', "", s, flags=re.S)
                self.assertNotIn("Mortal", s, (lang, sid))

    def test_key_numbers(self):
        for lang, html in self.html.items():
            s15, s16 = section(html, "mortal-review"), section(html, "fold-later")
            for n in ("762", "63%", "58.5%", "201"):
                self.assertIn(n, s15, (lang, n))
            for n in ("13,552", "63.9%", "26.0%", "20.6%", "14.0%", "27.6%", "60.9%", "28"):
                self.assertIn(n, s16, (lang, n))


if __name__ == "__main__":
    unittest.main()
