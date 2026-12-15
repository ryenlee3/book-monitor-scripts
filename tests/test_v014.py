"""Spec v0.14 (Dec 15): the engine's CROSSINGS block and breadth line, and the v0.14 note rules (no Also today, no
Media/Event/Dividend items, AI at most 5, pre-market and after-hours quotes only for names reporting that day).
Notes of earlier versions must render and check exactly as the scripts at 97b4e40 did. New fixtures use made-up
tickers."""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]
import check  # noqa: E402
import fixtures  # noqa: E402
import render  # noqa: E402

BASE = "97b4e40"  # main before v0.14 (the screener guard); the live task pinned 940e42f, an ancestor of it
HOLD = ["ALFA", "BRAV", "CHRL"]
WATCH = ["DLTA", "ECHO"]
BREADTH = "62.4% of the 3,952 names in our universe (2026-09-30 list) closed above their 200-day average on 2026-11-05."
CROSS = ["ALFA 2026-11-05 closed above its 200-day average (182.40 vs 180.10)",
         "BRAV 2026-11-05 50-day average crossed below the 200-day (612.30 vs 615.80)",
         "CHRL 2026-11-05 RSI(14) closed over 70 (71.8)",
         "DLTA 2026-11-05 new 52-week low (81.20)",
         "ECHO 2026-11-05 volume 2.6x its 20-day average",
         "ALFA 2026-11-05 insider cluster: 3 open-market buyers in 30 days (Form 4)"]


def email(lines, market=None, crossings=None):
    """A Book facts email in the engine's format, with an optional CROSSINGS block after END MARKET."""
    t = fixtures.facts_email(lines, market)
    if crossings is None:
        return t
    head, tail = t.rsplit("\nEmail a ticker", 1)
    return head + "--- CROSSINGS ---\n" + "\n".join(crossings) + "\n--- END CROSSINGS ---\n\nEmail a ticker" + tail


def v14_note(crossings=CROSS, breadth=True):
    market = fixtures.MARKET + ([BREADTH] if breadth else [])
    d = fixtures.note(hold=HOLD, watch=WATCH, v2=True, market=market)
    d.update(version="v0.14", date_label="Fri Nov 6", subject="Book update, [Fri Nov 6]: test")
    d["list"]["targets"] = "none"
    d["sedi_names"] = []
    if crossings is not None:
        d["crossings"] = list(crossings)
    return d


def v14_email(crossings=CROSS, breadth=True):
    return email(fixtures.facts_lines(HOLD, WATCH, v2=True), fixtures.MARKET + ([BREADTH] if breadth else []), crossings)


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def dump(path, d):
    write(path, json.dumps(d))


def git_show(path):
    return subprocess.run(["git", "-C", ROOT, "show", "%s:%s" % (BASE, path)], check=True, capture_output=True,
                          text=True).stdout


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def files(self, d, src=None, h=None, t=None):
        hh, tt = render.render_note(d)
        h, t = h if h is not None else hh, t if t is not None else tt
        paths = [os.path.join(self.dir, n) for n in ("n.json", "n.html", "n.txt", "f.txt")]
        dump(paths[0], d)
        write(paths[1], h)
        write(paths[2], t)
        if src is None:
            return paths[:3]
        write(paths[3], src)
        return paths

    def check(self, d, src=None, **kw):
        return check.check_note(*self.files(d, src, **kw))

    def assertFails(self, res, words):
        self.assertTrue(any(words in f for f in res[0]), "no FAIL containing %r in %r" % (words, res[0]))

    def assertNoFail(self, res):
        self.assertEqual(res[0], [])


class Versions(unittest.TestCase):
    def test_version_tuple(self):
        for v, want in (("v0.9", (0, 9)), ("v0.13", (0, 13)), (None, (0, 0)), ("", (0, 0)), ("next", (0, 0)),
                        ("v0.14", (0, 14)), ("v0.15", (0, 15)), ("0.14", (0, 14))):
            self.assertEqual(render.version_tuple(v), want, v)

    def test_gate_is_numeric_not_text(self):
        # as text "v0.9" >= "v0.14"; as numbers it is older
        for v, new in (("v0.9", False), ("v0.13", False), (None, False), ("v0.14", True), ("v0.15", True)):
            d = {} if v is None else {"version": v}
            self.assertIs(render.is_v14(d), new, v)
            self.assertIs(check.is_v14(d), new, v)


class OldNotesUnchanged(Base):
    """Old-version notes: byte-identical HTML and text to render.py at BASE, and the same checker output as check.py
    at BASE."""

    def setUp(self):
        super().setUp()
        self.old = os.path.join(self.dir, "old")
        os.makedirs(self.old)
        for f in ("render.py", "check.py"):
            write(os.path.join(self.old, f), git_show(f))

    def cases(self):
        late = fixtures.full_note(premarket=6)
        late["late_run"] = True
        v13 = fixtures.full_note(premarket=8)
        v13["version"] = "v0.13"
        nover = fixtures.note(v2=True, market=fixtures.MARKET)
        del nover["version"]
        return {"note": fixtures.note(), "note_v2_market": fixtures.note(v2=True, market=fixtures.MARKET),
                "full_premarket": fixtures.full_note(items=2, premarket=10), "full_late": late, "full_v013": v13,
                "no_version": nover, "no_facts": fixtures.note(facts=False)}

    def test_render_byte_identical(self):
        for name, d in self.cases().items():
            p = os.path.join(self.dir, name + ".json")
            dump(p, d)
            out = os.path.join(self.dir, "out_" + name)
            subprocess.run([sys.executable, os.path.join(self.old, "render.py"), "note", p, out], check=True,
                           capture_output=True)
            h, t = render.render_note(d)
            self.assertEqual(open(os.path.join(out, "note.html"), encoding="utf-8").read(), h, name)
            self.assertEqual(open(os.path.join(out, "note.txt"), encoding="utf-8").read(), t, name)

    def test_check_output_identical(self):
        src = fixtures.facts_email(fixtures.facts_lines(v2=True), fixtures.MARKET)
        for name, d in self.cases().items():
            if name == "no_facts":
                paths = self.files(d)
            else:
                paths = self.files(d, src if d.get("market_facts") else fixtures.facts_email(fixtures.facts_lines(
                    v2=bool(d["facts"] and "over 5 days" in "".join(d["facts"])))))
            old = subprocess.run([sys.executable, os.path.join(self.old, "check.py")] + paths, capture_output=True, text=True)
            new = subprocess.run([sys.executable, os.path.join(ROOT, "check.py")] + paths, capture_output=True, text=True)
            self.assertEqual((old.returncode, old.stdout), (new.returncode, new.stdout), name)


class Crossings(Base):
    def test_block_and_lines(self):
        t = v14_email()
        self.assertEqual(render.crossings_block(t), CROSS)
        self.assertIsNone(render.crossings_block(fixtures.facts_email(fixtures.facts_lines())))
        self.assertEqual(render.market_block(t)[-1], BREADTH)

    def test_rendered_verbatim_in_html_and_text(self):
        h, t = render.render_note(v14_note())
        self.assertIn("Crossings", h)
        for l in CROSS:
            self.assertIn(render.e(l), h)
            self.assertIn(l, t)
        self.assertNotIn("<a ", h.split("Crossings", 1)[1].split("Holdings", 1)[0])

    def test_matching_note_passes(self):
        self.assertNoFail(self.check(v14_note(), v14_email()))

    def test_one_character_changed(self):
        d = v14_note(crossings=[CROSS[0].replace("182.40", "182.41")] + CROSS[1:])
        self.assertFails(self.check(d, v14_email()), "Crossings line 1 differs from the source")

    def test_line_count_differs(self):
        self.assertFails(self.check(v14_note(crossings=CROSS[:-1]), v14_email()), "Crossings: note.json has 5 lines")

    def test_note_crossings_without_block_in_source(self):
        self.assertFails(self.check(v14_note(), v14_email(crossings=None)), "source email has no CROSSINGS block")

    def test_block_in_source_but_not_in_note_warns(self):
        F, W, _ = self.check(v14_note(crossings=None), v14_email())
        self.assertEqual(F, [])
        self.assertTrue(any("no crossings" in w for w in W), W)

    def test_no_source_email_no_crossings_check(self):
        d = v14_note()
        del d["facts"]
        F, _, _ = self.check(d)
        self.assertFalse([f for f in F if "rossing" in f], F)

    def test_line_dropped_from_html_fails(self):
        d = v14_note()
        h, _ = render.render_note(d)
        self.assertFails(self.check(d, v14_email(), h=h.replace(render.e(CROSS[2]), "")),
                         "Crossings line not shown in the note's HTML")

    def test_none_line(self):
        none = ["No crossings on 2026-11-05."]
        self.assertNoFail(self.check(v14_note(crossings=none), v14_email(crossings=none)))

    def test_screener_guard_never_trips(self):
        lines = CROSS + ["No crossings on 2026-11-05.", "+12 more events (see the site)"]
        d = v14_note(crossings=lines)
        h, t = render.render_note(d)
        self.assertEqual(check.check_screener(h, t, v14_email(crossings=lines)), [])

    def test_cap_of_60_lines_and_more_line_fits_72_kb(self):
        names = ["Z%03d" % i for i in range(30)]
        lines = ["%s 2026-11-05 %s" % (names[i % 30], e) for i, e in enumerate(
            [c.split(" ", 2)[2] for c in CROSS] * 10)][:60] + ["+90 more events (see the site)"]
        d = fixtures.full_note(items=1, premarket=0)
        d.update(version="v0.14", date_label="Fri Nov 6", crossings=lines, market_facts=fixtures.MARKET + [BREADTH])
        d["also_today"] = []
        d["ai"] = d["ai"][:5]
        src = email(fixtures.facts_lines(), fixtures.MARKET + [BREADTH], lines)
        F, W, ok = self.check(d, src)
        self.assertEqual(F, [])
        self.assertLess(len(render.render_note(d)[0].encode("utf-8")), check.MAX_KB * 1024)


class Breadth(Base):
    def test_parsed_and_shown(self):
        M = render.parse_market(fixtures.MARKET + [BREADTH])
        self.assertEqual((M["breadth"]["pct"], M["breadth"]["n"], M["breadth"]["list_date"], M["breadth"]["date"]),
                         (62.4, 3952, "2026-09-30", "2026-11-05"))
        h, _ = render.render_note(v14_note())
        self.assertIn("Above 200-day", h)
        self.assertIn(">62.4%<", h)

    def test_tampered_value_fails(self):
        d = v14_note()
        h, _ = render.render_note(d)
        self.assertFails(self.check(d, v14_email(), h=h.replace(">62.4%<", ">61.4%<")),
                         "Above 200-day shows 61.4%, the facts block says 62.4%")

    def test_no_breadth_line_no_row(self):
        h, _ = render.render_note(v14_note(breadth=False, crossings=None))
        self.assertNotIn("Above 200-day", h)


class V14Rules(Base):
    def src(self):
        return v14_email()

    def test_todays_email_format_passes(self):
        # v0.14 goes live before the engine's change: no CROSSINGS, no breadth line in the email
        d = v14_note(crossings=None, breadth=False)
        self.assertNoFail(self.check(d, v14_email(crossings=None, breadth=False)))

    def test_also_today(self):
        d = v14_note()
        d["also_today"] = [{"ticker": "ALFA", "text": "Sponsored a marathon.", "links": fixtures._links(1)}]
        self.assertFails(self.check(d, self.src()), "Also today has 1 items")
        self.assertNotIn("Also today", render.render_note(d)[0])
        old = copy.deepcopy(d)
        old["version"] = "v0.13"
        self.assertNotIn("Also today has", " ".join(self.check(old, self.src())[0]))
        self.assertIn("Also today", render.render_note(old)[0])

    def test_categories(self):
        for cat, bad in (("Media", True), ("Event", True), ("Dividend", True), ("Dividend change", False),
                         ("Analyst", False), ("Rating", False)):
            d = v14_note()
            d["holdings"][0]["items"][0]["category"] = cat
            F = self.check(d, self.src())[0]
            self.assertEqual(any("unknown category" in f for f in F), bad, cat)
            d["version"] = "v0.13"
            self.assertFalse(any("unknown category" in f for f in self.check(d, self.src())[0]), cat)

    def test_ai_cap(self):
        item = {"name": "Lab", "company": "Private lab", "date": "2026-11-05", "category": "Deal",
                "text": "Signed a compute agreement.", "links": fixtures._links(1)}
        d = v14_note()
        d["ai"] = [dict(item, name="Lab %d" % k) for k in range(5)]
        self.assertNoFail(self.check(d, self.src()))
        d["ai"].append(dict(item, name="Lab 6"))
        self.assertFails(self.check(d, self.src()), "AI section has 6 items (max 5)")
        d["ai"] += [dict(item, name="Lab %d" % k) for k in (7, 8)]
        d["version"] = "v0.13"
        self.assertFalse(any("AI section" in f for f in self.check(d, self.src())[0]))

    def quoted(self, **extra):
        d = v14_note()
        d.update(extra)
        for p in d["prices"]["holdings"]:
            p["premarket"] = {"price": p["close"] * 1.03, "time": "7:05am"}
        d["prices"]["watchlist"][0]["afterhours"] = {"price": d["prices"]["watchlist"][0]["close"] * 1.04, "time": "7:59pm"}
        return d

    def test_reporting_today(self):
        d = self.quoted(earnings=[{"ticker": "ALFA", "kind": "results", "status": "held", "label": "Q3 results",
                                   "paragraphs": []},
                                  {"ticker": "CHRL", "kind": "preview", "status": "held", "label": "Q3 preview",
                                   "paragraphs": []}],
                        next_earnings=[{"date": "Nov 6", "names": ["BRAV*"]}, {"date": "Nov 9", "names": ["DLTA*"]}])
        self.assertEqual(render.reporting_today(d), {"ALFA", "BRAV"})
        self.assertEqual(render.reporting_today(dict(d, date_label="Nov 6")), {"ALFA", "BRAV"})

    def test_quotes_only_for_names_reporting(self):
        d = self.quoted(earnings=[{"ticker": "ALFA", "kind": "results", "status": "held", "label": "Q3 results",
                                   "paragraphs": []}],
                        next_earnings=[{"date": "Nov 6", "names": ["BRAV*"]}])
        F = self.check(d, self.src())[0]
        self.assertFails((F,), "CHRL has a pre-market quote but does not report earnings today")
        self.assertFails((F,), "DLTA has a after-hours quote but does not report earnings today")
        self.assertFalse([f for f in F if f.startswith(("ALFA has", "BRAV has"))], F)
        h, _ = render.render_note(d)
        pm = h.split("Pre-market, as of", 1)[1].split("</div>", 1)[0]
        self.assertIn("ALFA", pm)
        self.assertIn("BRAV", pm)
        self.assertNotIn("CHRL", pm)
        self.assertNotIn("After-hours", h)
        old = copy.deepcopy(d)
        old["version"] = "v0.13"
        self.assertFalse([f for f in self.check(old, self.src())[0] if "quote but" in f])
        self.assertIn("CHRL", render.render_note(old)[0].split("Pre-market, as of", 1)[1].split("</div>", 1)[0])

    def test_size_message_has_no_also_today(self):
        d = v14_note()
        h, _ = render.render_note(d)
        F = self.check(d, self.src(), h=h + "x" * (check.MAX_KB * 1024))[0]
        msg = next(f for f in F if "KB limit" in f)
        self.assertNotIn("Also today", msg)


class PinnedChecker(Base):
    """The scripts the live task pins (BASE and its ancestor) on the new email and a v0.14 note: no FAIL, so the 07:20
    note keeps going out while the engine's change lands before the task is re-pinned."""

    def test_base_check_on_new_format(self):
        old = os.path.join(self.dir, "old")
        os.makedirs(old)
        for f in ("render.py", "check.py"):
            write(os.path.join(old, f), git_show(f))
        for d in (v14_note(), v14_note(crossings=None)):
            # the old task never sets crossings; render the note with the old renderer, as the old task would
            d = {k: v for k, v in d.items() if k != "crossings"}
            p = os.path.join(self.dir, "n.json")
            dump(p, d)
            out = os.path.join(self.dir, "o")
            subprocess.run([sys.executable, os.path.join(old, "render.py"), "note", p, out], check=True, capture_output=True)
            src = os.path.join(self.dir, "f.txt")
            write(src, v14_email())
            r = subprocess.run([sys.executable, os.path.join(old, "check.py"), p, os.path.join(out, "note.html"),
                                os.path.join(out, "note.txt"), src], capture_output=True, text=True)
            self.assertNotIn("FAIL:", r.stdout, r.stdout)
            self.assertIn("WARN: Market facts line not understood: 62.4% of the 3,952", r.stdout)


if __name__ == "__main__":
    unittest.main()
