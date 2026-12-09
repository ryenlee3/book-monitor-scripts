"""Dec 9 guard: stock-engine's screener email (own subject "Screener <date>: queue N", marker first line, queue lines
"breakdown TICKER") must never feed the Book update. FAIL only on positive evidence; a normal Book facts email and
note pass unchanged, whatever their first line."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]
import check  # noqa: E402
import fixtures  # noqa: E402
import render  # noqa: E402

SCREENER_EMAIL = ("SCREENER (research funnel: facts and ranks only; not advice)\n\n"
                  "Gated 2,676; scored 1,900. Fundamentals as of 2026-12-08.\n\nBREAKDOWN QUEUE\n"
                  "breakdown AVGO\nbreakdown CSU.TO\n\nLISTS\nMomentum list: 25 names, 3 new\n")


class Guard(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.d = fixtures.note()
        self.src = fixtures.facts_email(fixtures.facts_lines())

    def run_check(self, h=None, t=None, src=None):
        hh, tt = render.render_note(self.d)
        h, t = h if h is not None else hh, t if t is not None else tt
        paths = [os.path.join(self.dir, n) for n in ("n.json", "n.html", "n.txt", "f.txt")]
        json.dump(self.d, open(paths[0], "w"))
        open(paths[1], "w").write(h)
        open(paths[2], "w").write(t)
        open(paths[3], "w").write(src if src is not None else self.src)
        return check.check_note(*paths)[0]

    def screener_fails(self, F):
        return [f for f in F if "creener" in f]

    def test_normal_note_and_source_pass(self):
        self.assertEqual(self.screener_fails(self.run_check()), [])

    def test_source_without_a_book_facts_first_line_passes(self):
        src = "No change in any of the 3 names since the last run (2026-11-02).\n\n" + self.src
        self.assertEqual(self.screener_fails(self.run_check(src=src)), [])

    def test_screener_email_as_source_fails(self):
        F = self.screener_fails(self.run_check(src=SCREENER_EMAIL))
        self.assertIn("The source email is the screener email, not the Book facts email", F)
        F = self.screener_fails(self.run_check(src="Screener 2026-12-08: queue 2\n\n" + self.src))
        self.assertIn("The source email is the screener email, not the Book facts email", F)

    def test_screener_lines_in_the_note_fail(self):
        h, t = render.render_note(self.d)
        F = self.screener_fails(self.run_check(t=t + "\nbreakdown CSU.TO\n"))
        self.assertIn("Screener queue line in the note's plain text: breakdown CSU.TO", F)
        F = self.screener_fails(self.run_check(h=h.replace("</body>", "<p>breakdown AVGO</p></body>")))
        self.assertIn("Screener queue line in the note's HTML: breakdown AVGO", F)
        F = self.screener_fails(self.run_check(t=t + "\nSCREENER (research funnel: facts and ranks only)\n"))
        self.assertIn("Screener marker line in the note's plain text", F)

    def test_ordinary_words_do_not_trip_it(self):
        h, t = render.render_note(self.d)
        t2 = t + "\nAnalysts expect a breakdown of segment results next quarter.\nbreakdown of costs\n"
        self.assertEqual(self.screener_fails(self.run_check(t=t2)), [])


if __name__ == "__main__":
    unittest.main()
