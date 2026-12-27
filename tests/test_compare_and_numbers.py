"""TeX-free tests for compare_decks.py and check_numbers.py.

The decks are drawn with PyMuPDF, so these run in CI. Every number and name is
invented.
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pymupdf

SCRIPTS = next(p for p in (
    Path(__file__).resolve().parents[1] / "skills" / "econ-slides" / "scripts",
    Path(__file__).resolve().parents[1]) if (p / "compare_decks.py").is_file())
sys.path.insert(0, str(SCRIPTS))
import check_deck  # noqa: E402
import compare_decks  # noqa: E402
W, H = 454, 255


def deck(path, slides):
    """slides: dicts with title, lines, number and optional gap, size, down (the
    text starts lower), button, shape (True or a colour), footer, note (above it),
    draw (a function that gets the page)."""
    doc = pymupdf.open()
    for _ in slides:
        doc.new_page(width=W, height=H)
    for i, spec in enumerate(slides):
        page = doc[i]
        page.insert_text((22, 24), spec["title"], fontsize=14)
        y = 60 + spec.get("down", 0)
        for line in spec["lines"]:
            page.insert_text((22, y), line, fontsize=spec.get("size", 10))
            y += spec.get("gap", 16)
        page.insert_text((420, 250), spec["number"], fontsize=6)
        if spec.get("footer"):
            page.insert_text((22, 250), spec["footer"], fontsize=6)
        if spec.get("note"):
            page.insert_text((22, 240), spec["note"], fontsize=6)
        if spec.get("shape"):
            colour = (0, 0, 0) if spec["shape"] is True else spec["shape"]
            page.draw_line((30, 200), (200, 200), color=colour, width=2)
        if "draw" in spec:
            spec["draw"](page)
        if "button" in spec:
            text, target = spec["button"]
            page.insert_text((330, 232), text, fontsize=7)
            page.insert_link({"kind": pymupdf.LINK_GOTO, "from": pymupdf.Rect(326, 222, 380, 236),
                              "page": target, "to": pymupdf.Point(0, 0)})
    doc.save(path)
    doc.close()


def slide(n, title, *lines, **extra):
    return {"number": str(n), "title": title, "lines": list(lines), **extra}


def views(n, title, *lines, **extra):
    """One slide whose lines appear one by one: a page per view."""
    return [slide(n, title, *lines[:k], **extra) for k in range(1, len(lines) + 1)]


BASE = [
    slide("1 / 4", "Question", "Do rents rise after a tram line opens?"),
    slide("2 / 4", "Result", "Rents rise by 0.42 log points in small towns.",
          "The effect is larger for flats.", button=("Details", 4)),
    slide("3 / 4", "Mechanism", "A short ride makes each flat worth more.",
          "Landlords ask more for a short ride."),
    slide("4 / 4", "Conclusion", "The line helps the landlords, not the tenants."),
    slide("A1", "Backup: small towns", "Every estimate by town size.", button=("Back", 1)),
]


# A long talk: eight slides and two backups; the last slide has a button.
LONG = {name: (title, lines) for name, title, *lines in (
    ("question", "Question", "Do rents rise after a tram line opens?"),
    ("history", "A short history", "Trams came to the south a century ago."),
    ("data", "Data", "Rental contracts of every flat for 12 years."),
    ("design", "Design", "Towns with a new line against towns without one."),
    ("result", "Main result", "Rents rise by 0.42 log points in small towns."),
    ("size", "Large towns", "In large towns the change is 0.05 log points."),
    ("theory", "Mechanism", "A short ride makes each flat worth more."),
    ("end", "Conclusion", "The line helps the landlords, not the tenants."),
    ("placebo", "Placebo lines", "Lines that were never built leave rents alone."),
    ("sample", "Sample", "We drop flats that we see in one year only."))}


def talk(main, backups, **changes):
    """Slides by name, numbered as Beamer does; ``changes`` by name."""
    numbers = [f"{k} / {len(main)}" for k in range(1, len(main) + 1)] \
        + [f"A{k}" for k in range(1, len(backups) + 1)]
    return [slide(number, LONG[name][0], *changes.get(name, {}).get("lines", LONG[name][1]),
                  **{k: v for k, v in changes.get(name, {}).items() if k != "lines"})
            for number, name in zip(numbers, [*main, *backups])]


FULL = talk(list(LONG)[:8], list(LONG)[8:])


def script_pdf(path, pages):
    """A speaker script as an article: portrait pages, the number alone below."""
    doc = pymupdf.open()
    for number, lines in enumerate(pages, 1):
        page = doc.new_page(width=612, height=792)
        for k, line in enumerate(lines):
            page.insert_text((72, 90 + 18 * k), line, fontsize=14 if k == 0 else 11)
        page.insert_text((303, 750), str(number), fontsize=10)
    doc.save(path)
    doc.close()


SCRIPT = [["Slide 1: Why rents rise (1.5 min)",
           "Thank you for having me. A tram line opens and rents rise.",
           "[Click 1] The effect is 0.42 log points in small towns.",
           "Let me show you where this number comes from."],
          ["Slide 2: The data (1 min)",
           "We observe every tenant in the register for ten years.",
           "[Click 1] A line opens when its first tram runs."],
          ["Slide 3: Conclusion (0.5 min)", "The line helps the landlords. Thank you."]]


def run(script, *args):
    done = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8")
    return done.returncode, done.stdout, done.stderr


class CompareDecks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        deck(self.dir / "old.pdf", BASE)

    def compare(self, slides, *args):
        deck(self.dir / "new.pdf", slides)
        code, out, err = run("compare_decks.py", self.dir / "old.pdf",
                             self.dir / "new.pdf", "--json", *args)
        self.assertIn(code, (0, 1), err)
        rows = json.loads(out)["slides"]
        return code, {(r["before"] or r["after"])["title"]: r for r in rows if r["kinds"]}

    def edited(self, index, **change):
        return [dict(s, **change) if i == index else s for i, s in enumerate(BASE)]

    def test_same_deck_reports_nothing(self):
        self.assertEqual(self.compare(BASE, "--allow", "numbers"), (0, {}))

    def test_each_kind_of_change(self):
        lines = BASE[1]["lines"]
        cases = {
            "numbers": dict(lines=[lines[0].replace("0.42", "0.24"), lines[1]]),
            "wording": dict(lines=[lines[0], "The effect is smaller for flats."]),
            "type": dict(size=9.0),
            "layout": dict(gap=26),
            "figure": dict(shape=True),
            "title": dict(title="Results"),
        }
        for kind, change in cases.items():
            with self.subTest(kind=kind):
                code, rows = self.compare(self.edited(1, **change), "--allow", "order")
                self.assertEqual(code, 1)
                self.assertEqual(list(rows), ["Result"])
                self.assertIn(kind, rows["Result"]["outside_request"])

    def between(self, old, new, *args):
        """Two whole decks: exit status and the rows with a change, by title."""
        paths = self.dir / "one.pdf", self.dir / "two.pdf"
        for path, slides in zip(paths, (old, new)):
            deck(path, slides)
        code, out, err = run("compare_decks.py", *paths, "--json", *args)
        self.assertIn(code, (0, 1), err)
        return code, {(r["before"] or r["after"])["title"]: r
                      for r in json.loads(out)["slides"] if r["kinds"]}

    def text(self, *args):
        """The report on the two decks that ``between`` made last."""
        return run("compare_decks.py", self.dir / "one.pdf", self.dir / "two.pdf", *args)[1]

    def test_a_note_at_the_foot_belongs_to_its_slide(self):
        def one_slide(number):
            note = f"The sample has {number} flats; the standard error is 0.42."
            return [BASE[0], *views("2 / 4", "Result", *"abcd", note=note), *BASE[2:]]
        code, rows = self.between(one_slide("12,480"), one_slide("11,480"), "--slides", "")
        self.assertEqual((code, rows["Result"]["kinds"]), (1, ["numbers"]))
        # The same note on some slides of a longer talk, and on the counter's line.
        for place in ("note", "footer"):
            for count in (3, 4):
                with self.subTest(place=place, count=count):
                    old, new = ([dict(s, **{place: f"Clustered by {n} towns."})
                                 if 2 <= i < 2 + count else s for i, s in enumerate(FULL)]
                                for n in (212, 121))
                    code, rows = self.between(old, new, "--slides", "")
                    self.assertEqual((code, [r["kinds"] for r in rows.values()]),
                                     (1, [["numbers"]] * count))

    def test_the_footer_of_the_talk_is_not_the_slides(self):
        def dated(month):            # the name of the section pushes the date
            return [dict(s, footer=f"{'Results' if i > 4 else 'Setting and data'}   {month} 2026")
                    for i, s in enumerate(FULL)]
        code, rows = self.between(dated("May"), dated("June"), "--slides", "")
        self.assertEqual((code, rows), (0, {}))
        text = self.text("--slides", "")
        self.assertRegex(text, 'note: footer text: ".* May 2026" -> ".* June 2026"')
        self.assertIn("Nothing outside the request, but the footer differs", text)
        # A renamed section is no change of its slides; one line quotes it.
        _, rows = self.between(*([dict(s, footer=name if i > 3 else "Setting")
                                  for i, s in enumerate(FULL)] for name in ("Results", "Tests")))
        self.assertLessEqual({k for r in rows.values() for k in r["kinds"]}, {"navigation"})
        self.assertEqual(self.text().count('"Results" -> "Tests"'), 1)
        many = [[slide(k, f"Slide {k}", f"Town {k} has a stop.", footer=name if k > 8 else
                       "Setting") for k in range(1, 15)] for name in ("Results", "Tests")]
        self.between(*many)
        self.assertIn('9, 10, 11, 12, 13, 14  footer "Results" -> "Tests"', self.text())

    def test_a_renamed_section_is_noted(self):
        for name, section in (("one", "Results"), ("two", "Tests")):
            deck(self.dir / "plain.pdf", BASE)
            with pymupdf.open(self.dir / "plain.pdf") as doc:
                doc.set_toc([[1, "Setting", 1], [1, section, 2]])
                doc.save(self.dir / f"{name}.pdf")
        self.assertIn('names of sections: "Results" -> "Tests"', self.text())

    def test_numbers_that_change_places_are_a_change_of_numbers(self):
        def line(a, b):
            return self.edited(1, lines=[
                f"Rents rise by {a} in small towns and by {b} in large towns."])
        code, rows = self.between(line(0.42, 0.24), line(0.24, 0.42), "--allow", "wording")
        self.assertEqual((code, rows["Result"]["kinds"]), (1, ["numbers"]))
        self.assertIn('"0.42 0.24" -> "0.24 0.42"', self.text())
        self.assertEqual(self.between(line(0.42, 0.24), line(0.24, 0.42),
                                      "--allow", "numbers")[0], 0)
        # A number that stays while the sentence is turned round is no new number.
        for new in ("In small towns, 0.42 is the rise and 0.24 the fall.",
                    "By 0.42 rents rise in towns, by 0.24 elsewhere."):
            _, rows = self.between(line(0.42, 0.24), self.edited(1, lines=[new]))
            self.assertEqual(rows["Result"]["kinds"], ["wording"], new)

    def test_accents_hyphens_spaces_and_stops_count_in_builds_of_one_engine(self):
        for old, new in (("Work by Nunez and Garcia.", "Work by Nu\u00f1ez and Garc\u00eda."),
                         ("Tenants re-sign the lease.", "Tenants resign the lease."),
                         ("Rents rise there fore.", "Rents rise therefore."),
                         ("It is 42. Then rents rise.", "It is 42, Then rents rise.")):
            with self.subTest(old):
                code, rows = self.between(
                    self.edited(1, lines=[old]), self.edited(1, lines=[new]), "--slides", "")
                self.assertEqual((code, rows["Result"]["kinds"]), (1, ["wording"]))
                quoted = rows["Result"]["changes"][0]
                self.assertNotEqual(quoted["before"], quoted["after"])

    def test_a_line_that_breaks_elsewhere_has_no_new_words(self):
        for old, new in ((["We count the well-known neighbourhoods."],
                          ["We count the well-", "known neighbour-", "hoods."]),
                         (["The years 2010\u20132020 and x = y + z."],
                          ["The years 2010\u2013", "2020 and x = y +", "z."])):
            _, rows = self.between(self.edited(1, lines=old), self.edited(1, lines=new))
            self.assertEqual(rows["Result"]["kinds"], ["layout"], new)

    def test_another_colour_of_the_same_brightness_is_seen(self):
        old, new = (self.edited(1, shape=c) for c in ((0, 0.35, 0.8), (0.75, 0.1, 0.1)))
        code, rows = self.between(old, new, "--slides", "")
        self.assertEqual((code, rows["Result"]["kinds"]), (1, ["figure"]))

    def figure(self, name, label, extra=""):
        """A bar chart with one label, as PDF or as PNG; ``extra`` shows nothing."""
        path = self.dir / name
        with pymupdf.open() as doc:
            page = doc.new_page(width=300, height=150)
            page.draw_rect((40, 30, 90, 130), fill=(0.2, 0.3, 0.7))
            page.insert_text((55, 25), label, fontsize=9, fontname="cour")
            if path.suffix == ".pdf":
                doc.update_stream(page.get_contents()[-1],
                                  doc.xref_stream(page.get_contents()[-1]) + extra.encode())
                doc.save(path)
            else:
                page.get_pixmap(dpi=200).save(path)
        return path

    def with_figure(self, path, more=lambda page: None, **change):
        """The deck with a figure file on slide 2; ``more`` draws beside it."""
        def draw(page):
            box = pymupdf.Rect(22, 80, 262, 200)
            if path.suffix == ".pdf":
                with pymupdf.open(path) as source:
                    page.show_pdf_page(box, source, 0)
            else:
                page.insert_image(box, filename=path)
            more(page)
        return self.edited(1, draw=draw, **change)

    def test_a_new_label_inside_a_figure_is_seen(self):
        shows = self.with_figure
        for kind in ("pdf", "png"):
            old, new = (self.figure(f"{n}.{kind}", f"3.{n}") for n in (1, 4))
            with self.subTest(kind):
                code, rows = self.between(shows(old), shows(new), "--slides", "")
                self.assertEqual((code, rows["Result"]["kinds"]), (1, ["figure"]))
        # Another file that looks the same is no change, but a note names the slide.
        old, new = self.figure("a.pdf", "3.1"), self.figure("b.pdf", "3.1", "\n0 0 m n\n")
        self.assertEqual(self.between(shows(old), shows(new), "--slides", ""), (0, {}))
        self.assertRegex(self.text(), "note: slide 2: another figure file .* no difference")
        self.assertIn("Nothing outside the request, except the figures named in the notes.",
                      self.text("--slides", ""))
        for accepted in (("--slides", "2"), ("--allow", "figure")):
            self.assertIn("Nothing outside the request.", self.text(*accepted))

    def test_a_small_new_digit_inside_a_figure_is_seen(self):
        for kind in ("pdf", "png"):
            old, new = (self.figure(f"small{n}.{kind}", f"0.{n}") for n in (6, 8))
            for down in (0, 2) if kind == "pdf" else (0,):     # text that moves too
                with self.subTest(kind, down=down):
                    code, rows = self.between(self.with_figure(old),
                                              self.with_figure(new, down=down), "--slides", "")
                    self.assertEqual((code, rows["Result"]["kinds"]), (1, ["figure"]))
                    self.assertEqual('labels "0.6" -> "0.8"' in self.text(), kind == "pdf")

    def test_a_light_colour_that_changes_or_moves_is_seen(self):
        def shaded(top, fill=(0.9, 0.9, 1)):
            return lambda page: page.draw_rect((282, top, 432, top + 14), fill=fill, color=None)
        logo = self.figure("logo.png", "3.1")
        for name, new in (("another row", shaded(120)), ("darker", shaded(100, (0.8, 0.8, 1))),
                          ("red", shaded(100, (1, 0.9, 0.9))), ("none", shaded(100, (1, 1, 1)))):
            for whole, change in (("plain", lambda draw: self.edited(1, draw=draw)),
                                  ("logo", lambda draw: self.with_figure(logo, draw))):
                with self.subTest(name, slide=whole):
                    code, rows = self.between(change(shaded(100)), change(new), "--slides", "")
                    self.assertEqual((code, list(rows)), (1, ["Result"]))
        # A picture of a table is compared in the pixels only.
        pictures = []
        for name, fill in (("one", (0.9, 0.9, 1)), ("two", (0.9, 1, 0.9))):
            with pymupdf.open() as doc:
                page = doc.new_page(width=300, height=150)
                page.draw_rect((40, 30, 200, 60), fill=fill, color=None)
                pictures.append(self.dir / f"{name}.png")
                page.get_pixmap(dpi=200).save(pictures[-1])
        code, rows = self.between(*map(self.with_figure, pictures), "--slides", "")
        self.assertEqual((code, rows["Result"]["kinds"]), (1, ["figure"]))
        self.assertEqual(self.between(*[self.with_figure(pictures[0])] * 2, "--slides", ""),
                         (0, {}))

    def test_an_arrow_that_changes_beside_an_accepted_number(self):
        def arrow(tip=200, dashes=None, end=200):
            back = tip - 4 if tip > 150 else tip + 4
            def draw(page):
                page.draw_line((100, 120), (end, 120), width=0.6, dashes=dashes)
                page.draw_polyline([(back, 118), (tip, 120), (back, 122)], width=0.6,
                                   fill=(0, 0, 0), closePath=True)
            return draw
        logo = self.figure("logo.pdf", "3.1")
        other = [BASE[1]["lines"][0].replace("0.42", "0.24"), BASE[1]["lines"][1]]
        for new, kinds in ((arrow(tip=100), ["numbers", "figure"]),
                           (arrow(dashes="[3 3] 0"), ["numbers", "figure"]),
                           (arrow(tip=190, end=190), ["numbers"])):    # it only got shorter
            for whole, change in (
                    ("plain", lambda draw, **c: self.edited(1, draw=draw, **c)),
                    ("logo", lambda draw, **c: self.with_figure(logo, draw, **c))):
                with self.subTest(kinds=kinds, slide=whole):
                    code, rows = self.between(change(arrow()), change(new, lines=other),
                                              "--allow", "numbers")
                    self.assertEqual((code, rows["Result"]["kinds"]), (len(kinds) - 1, kinds))

    def test_a_nav_file_beside_one_deck_only(self):
        # A stock theme prints no A1: only the .nav says where the backups start.
        old = [slide(k, f"Slide {k}", f"Town {k} has a stop.") for k in range(1, 7)]
        new = [dict(s, title="Stops 2") if i == 1 else s for i, s in enumerate(old)]
        nav = "".join(r"\headcommand {\beamer@framepages {%d}{%d}}" % (k, k) + "\n"
                      for k in range(1, 7)) + r"\headcommand {\beamer@appendixpages {5}}"
        for with_nav in (["one"], ["two"], ["one", "two"]):
            with self.subTest(with_nav):
                for name in ("one", "two"):
                    path = self.dir / f"{name}.nav"
                    path.unlink(missing_ok=True)
                    if name in with_nav:
                        path.write_text(nav)
                code, rows = self.between(old, new, "--slides", "2")
                self.assertEqual((code, [r["kinds"] for r in rows.values()]), (0, [["title"]]))
                self.assertEqual("only one of the two PDFs has the .nav" in self.text(),
                                 len(with_nav) == 1)

    def test_a_reversed_arrow_and_a_lost_underline_are_seen(self):
        def arrow(tip, back):
            def draw(page):
                page.draw_line((100, 120), (200, 120), width=0.6)
                page.draw_polyline([(back, 118.5), (tip, 120), (back, 121.5)], width=0.6)
            return self.edited(1, draw=draw)
        code, rows = self.between(arrow(200, 197.6), arrow(100, 102.4), "--slides", "")
        self.assertEqual((code, list(rows)), (1, ["Result"]))
        # The text may move a little at the same time and hide the line in the pixels.
        for down in (0, 2):
            with self.subTest(down=down):
                code, rows = self.between(
                    self.edited(1, draw=lambda page: page.draw_line((22, 61.5), (120, 61.5),
                                                                    width=0.4)),
                    self.edited(1, down=down), "--slides", "")
                self.assertEqual((code, rows["Result"]["kinds"]), (1, ["figure"]))

    def test_a_new_button_may_push_the_text(self):
        old = self.edited(2, title="Mechanism 2")
        for change, kinds in ((dict(down=-5, button=("Towns", 4)), ["navigation"]),
                              (dict(down=-9, button=("Towns", 4)), ["layout", "navigation"]),
                              (dict(down=-5, gap=20, button=("Towns", 4)),
                               ["layout", "navigation"]),
                              (dict(down=-5), ["layout"])):
            _, rows = self.between(old, self.edited(2, title="Mechanism 2", **change))
            self.assertEqual(rows["Mechanism 2"]["kinds"], kinds, change)

    def test_a_button_on_a_slide_with_many_views(self):
        def talk_(**extra):
            return [BASE[0], *views("2 / 4", "Result", *"abcde", **extra), *BASE[2:]]
        code, rows = self.between(talk_(button=("Details", 8)), talk_(), "--slides", "")
        self.assertEqual((code, rows["Result"]["kinds"]), (1, ["buttons"]))
        deck(self.dir / "one.pdf", talk_(button=("Details", 8)))
        rows = json.loads(run("compare_decks.py", "--map", self.dir / "one.pdf", "--json")[1])
        self.assertEqual([b["to"] for b in rows[1]["buttons"]], ["A1"])

    def test_ranges_of_slides(self):
        new = [dict(s, title=s["title"] + " now") if i in (1, 2, 8) else s
               for i, s in enumerate(FULL)]
        for asked, code in (("2-3,A1", 0), ("2-3", 1), ("1-8,A1-A2", 0), ("A1-2,2,3", 0),
                            ("3-A1", 1)):
            self.assertEqual(self.between(FULL, new, "--slides", asked)[0], code, asked)
        for asked, says in (("2-19", "no slide 19"), ("5-2", "before slide 5")):
            code, _, err = run("compare_decks.py", self.dir / "one.pdf", self.dir / "two.pdf",
                               "--slides", asked)
            self.assertEqual(code, 2)
            self.assertIn(says, err)

    def test_every_page_that_changed_is_named(self):
        def talk_(first):
            return [BASE[0], slide("2 / 4", "Result", first), slide("2 / 4", "Result", first, "b"),
                    slide("2 / 4", "Result", "Only this stays."), *BASE[2:]]
        _, rows = self.between(talk_("Rents rise by 0.42."), talk_("Rents rise by 0.24."))
        self.assertEqual(rows["Result"]["changed_pages"], [2, 3])
        self.assertIn("2 (PDF p2-3)", self.text())

    def test_a_slide_merged_into_another(self):
        old = [BASE[0], slide("2 / 4", "Small towns", "Rents rise by 0.42 near a stop.",
                              "Flats without a lift gain nothing at all."),
               slide("3 / 4", "Large towns", "Buses already served most streets there.",
                     "Rents change by 0.05 log points only."), BASE[3]]
        new = [old[0], dict(old[1], title="All towns", lines=old[1]["lines"] + old[2]["lines"]),
               old[3]]
        self.between(old, new)
        self.assertIn("Large towns: most of its text is now on slide 2", self.text())
        self.between(old, [old[0], old[1], old[3]])
        self.assertNotIn("most of its text", self.text())

    def test_an_inserted_slide_does_not_disturb_the_rest(self):
        new = [dict(s) for s in BASE]
        new.insert(1, slide("2 / 5", "Data", "Rental contracts of every flat."))
        for i, number in enumerate(["1 / 5", "2 / 5", "3 / 5", "4 / 5", "5 / 5", "A1"]):
            new[i]["number"] = number
        new[2]["button"], new[5]["button"] = ("Details", 5), ("Back", 2)
        code, rows = self.compare(new, "--allow", "added")
        self.assertEqual((code, {k: r["kinds"] for k, r in rows.items()}),
                         (0, {"Data": ["added"]}))

    def test_a_lost_and_a_redirected_button(self):
        lost = [s if i != 1 else {k: v for k, v in s.items() if k != "button"}
                for i, s in enumerate(BASE)]
        _, rows = self.compare(lost)
        self.assertIn("is gone", rows["Result"]["changes"][0]["note"])
        _, rows = self.compare(self.edited(4, button=("Back", 2)))
        self.assertIn("now 3", rows["Backup: small towns"]["changes"][0]["note"])

    def cut(self, new, *args):
        """Compare the long talk with ``new``: exit status, kinds by title, JSON, text."""
        deck(self.dir / "full.pdf", FULL)
        deck(self.dir / "cut.pdf", new)
        paths = self.dir / "full.pdf", self.dir / "cut.pdf"
        code, out, err = run("compare_decks.py", *paths, "--json", *args)
        self.assertIn(code, (0, 1), err)
        result = json.loads(out)
        text = run("compare_decks.py", *paths, *args)[1]
        return code, {(r["before"] or r["after"])["title"]: r["kinds"]
                      for r in result["slides"] if r["kinds"]}, result, text

    def test_a_cut_down_version(self):
        # Three slides are gone, one is a backup now, one got a button.
        new = talk(["question", "result", "theory", "end"], ["size", "placebo", "sample"],
                   result={"button": ("Large towns", 4)})
        code, kinds, result, text = self.cut(new)
        self.assertEqual(kinds, {
            "A short history": ["removed"], "Data": ["removed"], "Design": ["removed"],
            "Main result": ["navigation"], "Large towns": ["backup"]})
        self.assertEqual(result["summary"], {
            "unchanged": 6, "text": 0, "other": 0, "layout": 0, "moved": 0,
            "to_backup": 1, "to_talk": 0, "new": 0, "gone": 3})
        self.assertIn("6 kept unchanged, 0 changed in words or numbers, 0 layout only, "
                      "1 now backup, 0 new, 3 gone.", text)
        self.assertEqual(self.cut(new, "--allow", "removed,backup,navigation")[0], 0)
        for left_out in ("removed,backup", "removed,navigation"):
            self.assertEqual(self.cut(new, "--allow", left_out)[0], 1, left_out)
        # The way back to the long version.
        deck(self.dir / "old.pdf", new)
        _, rows = self.compare(FULL)
        self.assertEqual(rows["Large towns"]["kinds"], ["backup"])
        self.assertIn("buttons", rows["Main result"]["kinds"])

    def test_only_the_slide_that_was_moved_is_reported(self):
        names = list(LONG)[:8]
        for name, to in (("theory", 2), ("history", 6)):
            order = [n for n in names if n != name]
            order.insert(to, name)
            _, kinds, _, _ = self.cut(talk(order, list(LONG)[8:]))
            self.assertEqual(kinds, {LONG[name][0]: ["order"]})
        # Also when others are cut: the gap itself moves nothing.
        _, kinds, result, _ = self.cut(talk(["question", "result", "design", "end"], []))
        self.assertEqual([k for k in kinds.values() if k == ["order"]], [["order"]])
        self.assertEqual(result["summary"]["moved"], 1)

    def test_a_new_footer_or_total_is_no_change_of_a_slide(self):
        new = [dict(s, footer="Autumn workshop") for s in FULL]
        _, kinds, result, _ = self.cut(new)
        self.assertLessEqual({k for v in kinds.values() for k in v}, {"navigation"})
        self.assertEqual(result["summary"]["unchanged"], 10)
        self.assertEqual(self.cut(new, "--allow", "navigation")[0], 0)

    def test_a_lost_button_counts_beside_a_new_one(self):
        old = self.edited(1, button=("Details", 4))
        deck(self.dir / "old.pdf", old)
        code, rows = self.compare(self.edited(1, button=("Sample", 4)),
                                  "--allow", "navigation")
        self.assertEqual(code, 1)
        self.assertIn("buttons", rows["Result"]["outside_request"])

    def test_the_packet_leaves_out_slides_that_are_as_they_were(self):
        packet = self.dir / "p.pdf"
        new = talk(["question", "result", "theory", "end"], ["size"],
                   result={"lines": ["Rents rise by 0.24 log points in small towns."]},
                   theory={"button": ("Large towns", 4)})
        for args, pages in (((), 1), (("--allow", "numbers,removed"), 3)):
            self.cut(new, "--packet", packet, *args)
            with pymupdf.open(packet) as doc:
                pairs = [p for p in doc if "BEFORE" in p.get_text() and "AFTER" in p.get_text()]
                shown = [p.get_text() for p in pairs if "Large towns" in p.get_text()
                         or "0.24" in p.get_text()]
            self.assertEqual(len(shown), pages, args)

    def test_a_rounded_pixel_is_not_a_drawing(self):
        # A shift of a third of a point changes the edge of many letters.
        def near(shift, mark=None):
            page = pymupdf.open().new_page(width=W, height=H)
            for k in range(6):
                page.insert_text((30 + shift, 60 + 20 * k), "The line helps the landlords")
            if mark:
                page.draw_rect(mark, fill=(0, 0, 0))
            return page.parent.tobytes()

        def found(*new):
            for name, data in (("a", near(0)), ("b", near(*new))):
                (self.dir / f"{name}.pdf").write_bytes(data)
            code, out, _ = run("compare_decks.py", self.dir / "a.pdf", self.dir / "b.pdf",
                               "--json")
            return [k for r in json.loads(out)["slides"] for k in r["kinds"]]
        self.assertEqual(found(0.3), [])
        self.assertNotEqual(found(0, (300, 100, 330, 130)), [])

    def test_request_by_slide_and_by_kind(self):
        new = self.edited(1, lines=["Rents rise by 0.24 log points in small towns.",
                                    BASE[1]["lines"][1]])
        for args, code in ((["--slides", "2"], 0), (["--slides", "3"], 1),
                           (["--allow", "numbers"], 0), (["--allow", "wording"], 1),
                           (["--slides", ""], 1), ([], 0)):
            with self.subTest(args=args):
                self.assertEqual(self.compare(new, *args)[0], code)

    def test_packet_has_one_page_per_changed_slide(self):
        self.compare(self.edited(1, title="Results"), "--packet", self.dir / "p.pdf")
        with pymupdf.open(self.dir / "p.pdf") as packet:
            self.assertEqual(len(packet), 1)
            text = packet[0].get_text()
        for part in ("BEFORE", "AFTER", "Slide 2", "Results"):
            self.assertIn(part, text)

    def test_two_scripts(self):
        old, new, packet = (self.dir / f"{n}.pdf" for n in ("s1", "s2", "packet"))
        script_pdf(old, SCRIPT)
        script_pdf(new, SCRIPT)
        code, out, _ = run("compare_decks.py", old, new, "--slides", "")
        self.assertEqual((code, out.splitlines()[-2:]), (
            0, ["3 kept unchanged, 0 changed in words or numbers, 0 layout only, "
                "0 now backup, 0 new, 0 gone.", "Nothing outside the request."]))
        edited = [list(page) for page in SCRIPT]
        edited[1][1] = "We observe every landlord in the register for ten years."
        edited[1][2] = "[Click 2] A line opens when its first tram runs."
        edited.insert(2, ["Slide 3: The method (1 min)", "We compare markets before and "
                          "after an opening, one pair at a time."])
        script_pdf(new, edited)
        code, out, err = run("compare_decks.py", old, new, "--packet", packet, "--json")
        self.assertEqual(code, 0, err)
        rows = [(r["before"] and r["before"]["pages"], r["after"]["pages"], r["changes"])
                for r in json.loads(out)["slides"] if r["kinds"]]
        self.assertEqual([r[:2] for r in rows], [([2], [2]), (None, [3])])
        self.assertIn(("tenant", "landlord"),
                      [(c.get("before"), c.get("after")) for c in rows[0][2]])
        with pymupdf.open(packet) as pages:
            self.assertEqual(len(pages), 2)
            self.assertIn("landlord", pages[0].get_text())

    def exhibits(self, old, new):
        """The slides whose figure, table or chart is another one, and all kinds of change."""
        _, rows = self.between(old, new)
        return [t for t, r in rows.items() if r["exhibit"]], {k for r in rows.values() for k in r["kinds"]}

    def test_a_number_in_a_table_is_told_from_one_in_a_sentence(self):
        def results(cell, *lines, label="Rent", size=10, gap=60):
            def table(page):
                for k, row in enumerate(((label, cell, "0.4"), ("Hours worked in a small town", "3.0", "0.2"))):
                    end = 22 + pymupdf.get_text_length("Hours worked in a small town", fontsize=size)
                    for x, text in zip((22, end + gap, end + 2 * gap + 20), row):
                        page.insert_text((x, 100 + 14 * k), text, fontsize=size)
            return self.edited(1, lines=list(lines), draw=table)
        rise, town = "Rents rise by {} percent near a stop.", "Rents rise most in the 16 towns with a tram."
        old = results("6.1", rise.format("6.1"), town)
        for name, new, found in (
                ("the cell and the sentence", results("2.1", rise.format("2.1"), town), ["Result"]),
                ("the cell, as the sentence says already", results("16", rise.format("6.1"), town), ["Result"]),
                ("the sentence alone", results("6.1", rise.format("2.1"), town), []),
                ("the words of a sentence", results("6.1", rise.format("6.1") + " So do fares.", town), []),
                ("a cell with a unit", results("2.1bn", rise.format("6.1"), town), ["Result"]),
                ("a lost cell", results("", rise.format("6.1"), town), ["Result"])):
            with self.subTest(name):
                self.assertEqual(self.exhibits(old, new)[0], found)
        # A short line that states a size and the title are sentences too; the narrow
        # columns of a table in small type are not.
        for name, one, two, found in (
                ("two amounts", results("31bn", rise), results("11bn", rise), ["Result"]),
                ("short line", results("6.1", "Net gain: 1.3 percent"), results("6.1", "Net gain: 0.9 percent"), []),
                ("title", *(self.edited(1, title=f"Rents rise by {n} percent") for n in (6.1, 2.1)), []),
                ("narrow", *(results("3.3", rise, size=8, gap=g) if n else results("6.1", rise, size=8, gap=g)
                             for n in (0, 1) for g in (12,)), ["Result"]),
                ("one column", *(self.edited(1, lines=[rise, f"Rents in small towns {n}"]) for n in (6.1, 2.1)),
                 ["Result"]),
                ("one word apart", *(self.edited(1, lines=[rise, f"Rents in small towns {n} (0.4)"])
                                     for n in (6.1, 2.1)), ["Result"])):
            with self.subTest(name):
                self.assertEqual(self.exhibits(one, two)[0], found)

    def test_a_chart_that_the_deck_draws_itself(self):
        def chart(*high, box="a box", **change):
            def bars(page):
                for k, h in enumerate(high):
                    page.draw_rect((60 + 40 * k, 200 - h, 85 + 40 * k, 200), fill=(0.2, 0.3, 0.7), color=None)
                page.draw_rect((250, 120, 260 + 5 * len(box), 140), fill=(0.9, 0.9, 1), color=None)
                page.insert_text((255, 133), box, fontsize=8)
            return self.edited(1, draw=bars, **change)
        other = {"lines": ["Rents rise in small towns.", BASE[1]["lines"][1]]}
        for name, new, found, kinds in (
                ("other data", chart(30, 60, 90), ["Result"], {"figure"}),
                ("other data and words", chart(30, 60, 90, **other), ["Result"], {"wording", "numbers"}),
                ("other words", chart(90, 60, 30, **other), [], {"wording", "numbers"}),
                ("a box that grew with its words", chart(90, 60, 30, box="a wider box"), [], {"wording"})):
            with self.subTest(name):
                self.assertEqual(self.exhibits(chart(90, 60, 30), new), (found, kinds))

    def test_charts_that_changed_when_a_slide_came(self):
        def talk_with(names, high, bar):
            def draw(k):
                def page_with(page):              # a chart, and perhaps a progress bar at the top
                    page.draw_rect((100, 200 - high, 130, 200), fill=(0.2, 0.3, 0.7), color=None)
                    if bar:
                        page.draw_rect((0, 16, 454 * k / len(names), 19), fill=(0.8, 0.3, 0.2), color=None)
                return page_with
            return [dict(s, number="", draw=draw(k)) for k, s in enumerate(talk(names, []), 1)]
        names = list(LONG)[:8]
        fewer = [n for n in names if n != "data"]
        self.assertEqual(self.exhibits(talk_with(fewer, 40, False), talk_with(names, 60, False))[0],
                         [LONG[n][0] for n in fewer], "this is not the progress bar")
        self.assertEqual(self.exhibits(talk_with(fewer, 40, True), talk_with(names, 40, True)), ([], {"added"}))

    def test_a_line_that_states_a_size_is_a_sentence_from_two_words_up(self):
        for line, found in (
                ("1 Rents rise by 6 percent", True), ("6 percent higher rents", True), ("6% more hours", True),
                ("Rents rise by 3-7%", True), ("Rents near a stop: 6.1 [4.0, 8.2]", True),
                ("The effect on rents is 6.1 (1.2)", True), ("Net gain .42", True),
                ("Rents 6.1 0.4", False), ("Higher rents", False), ("95% confidence intervals", False)):
            with self.subTest(line):
                deck(self.dir / "one.pdf", [slide(1, "Result", line)])
                self.assertEqual(bool(compare_decks.read_deck(str(self.dir / "one.pdf"))[1][0].sentences()), found)
        for said, size in (("augmente de 6 pour cent", 1), ("un tiers du gain", 1), ("la moiti\u00e9 du gain", 1),
                           ("steigt um 6 Prozent", 1), ("\u63d0\u9ad8\u767e\u5206\u4e4b\u516d", 1),
                           ("\u4e24\u500d", 1), ("\u4e00\u534a", 1), ("une fois par an", 0), ("three tiers", 0)):
            with self.subTest(said):
                self.assertEqual(compare_decks.states_size(said), bool(size))

    def test_numbers_and_equations_in_a_math_font(self):
        lines = [".42***", "6.1/3.0", "t1", "wit = 2.1 Busit + ei"]
        deck(self.dir / "math.pdf", self.edited(1, lines=lines))
        with mock.patch.object(compare_decks, "MATH_FONT_RE", re.compile("Helvetica")):
            result = compare_decks.read_deck(str(self.dir / "math.pdf"))[1][1]
        self.assertEqual(result.loose_numbers(), [".42***", "6.1/3.0", "2.1"])
        self.assertEqual(result.sentences(), [], "an equation is no sentence")

    def test_a_chart_among_charts_of_its_kind(self):
        def drawn(draw, others):              # as many shapes on the other slides
            return [dict(s, draw=draw if k == 1 else others) for k, s in enumerate(BASE)]

        def bars(*high):
            return lambda page: [page.draw_rect((60 + 40 * k, 200 - h, 85 + 40 * k, 200), fill=(0.2, 0.3, 0.7),
                                                color=None) for k, h in enumerate(high)]

        def dots(*high):
            return lambda page: [page.draw_circle((60 + 40 * k, 200 - h), 2.5, fill=(0.2, 0.3, 0.7), color=None)
                                 for k, h in enumerate(high)]

        def curve(*high, colour=(0, 0, 1)):
            return lambda page: page.draw_polyline([(60 + 40 * k, 200 - h) for k, h in enumerate(high)], color=colour)

        def both(*draws):
            return lambda page: [draw(page) for draw in draws]

        def frame(page):
            page.draw_rect((18, 48, 300, 68), color=(0.8, 0, 0))

        def bullet(page):
            page.draw_rect((13, 52, 18, 57), fill=(0.2, 0.3, 0.7), color=None)

        def arrow(page):
            page.draw_bezier((150, 100), (170, 120), (180, 140), (182, 160), color=(0, 0, 0))
            page.draw_polyline([(178, 158), (186, 158), (182, 166)], fill=(0, 0, 0), color=None, closePath=True)
        rise, usual = bars(90, 60, 30), bars(50, 50, 50)
        title = {"title": "Rents fall"}
        for name, old, new, change, found in (
                ("a bar", rise, bars(20, 60, 30), {}, ["Result"]),
                ("a bar, and a word in bold", rise, bars(20, 60, 30), {"size": 11}, ["Result"]),
                ("dots", dots(20, 30, 80), dots(20, 70, 80), {}, ["Result"]),
                ("dots under another title", dots(20, 30, 80), dots(20, 70, 80), title, ["Result"]),
                ("a curve between the same ends", curve(20, 30, 80), curve(20, 70, 80), title, ["Result"]),
                ("another title only", both(curve(20, 30, 80), dots(20, 30, 80)),
                 both(curve(20, 30, 80), dots(20, 30, 80)), title, []),
                ("another colour", curve(20, 30, 80), curve(20, 30, 80, colour=(1, 0, 0)), {}, []),
                ("a frame around a sentence", rise, both(rise, frame), {}, []),
                ("a drawn bullet", rise, both(rise, bullet), {}, []),
                ("an arrow", rise, both(rise, arrow), {}, [])):
            with self.subTest(name):
                one, two = drawn(old, usual), drawn(new, usual)
                two[1] |= change
                self.assertEqual(self.exhibits(one, two)[0], found)

    def test_a_new_title_over_a_new_table(self):
        def small(title, *cells):       # too few words in common: one slide gone, one new
            return [BASE[0], slide("2 / 4", title, *cells), *BASE[2:]]
        old = small("Small towns gain", "6.1", "0.4")
        self.assertEqual(self.exhibits(old, small("Cities lose now", "2.1", "0.7")),
                         (["Cities lose now"], {"added", "removed", "buttons"}))
        self.assertEqual(self.exhibits(old, small("Cities lose now", "6.1", "0.4"))[0], [])

    def test_what_the_theme_draws_moves_on_with_the_slides(self):
        def themed(names, bar=True, **changes):
            def draw(k):
                def theme(page):                 # a counter in the headline and a progress bar
                    page.insert_text((400, 12), f"{k} / {len(names)}", fontsize=6)
                    page.draw_rect((0, 16, 454 * k / len(names), 19), fill=(0.2, 0.3, 0.7), color=None)
                return theme
            return [dict(s, number="", draw=draw(k)) for k, s in enumerate(talk(names, [], **changes), 1)]
        names = list(LONG)[:8]
        less = {"size": {"lines": ["In large towns the change is 0.02 log points."]}}
        code, rows = self.between(themed([n for n in names if n != "data"]), themed(names, **less),
                                  "--allow", "added")
        self.assertEqual((code, {t: r["kinds"] for t, r in rows.items()}),
                         (1, {"Data": ["added"], "Large towns": ["numbers"]}))
        self.assertIn("progress bar of the theme", self.text())
        self.assertFalse(rows["Large towns"]["exhibit"], "the counter is no table")
        # The counter must not hide what is drawn differently, and without a slide more or
        # less a bar that differs is a change.
        old, new = themed(names), themed(names)
        for s in new[4:]:
            s["draw"] = lambda page, draw=s["draw"]: (draw(page), page.draw_rect((0, 16, 9, 22), fill=(1, 0, 0)))
        self.assertEqual({t: r["kinds"] for t, r in self.between(old, new)[1].items()},
                         {LONG[n][0]: ["figure"] for n in names[4:]})

    def test_slide_counters_of_many_forms(self):
        names = list(LONG)[:8]
        for form in ("{} / {}", "{} of {}", "{} | {}", "{} ({})", "[{}/{}]", "({}/{})"):
            for top in (False, True):
                def counted(names):
                    n = len(names)
                    return [dict(s, number="" if top else form.format(k, n), draw=lambda page, k=k: page.insert_text(
                        (400, 12), form.format(k, n) if top else "", fontsize=6))
                        for k, s in enumerate(talk(names, []), 1)]
                with self.subTest(form=form, top=top):
                    _, rows = self.between(counted([n for n in names if n != "data"]), counted(names))
                    self.assertEqual({t: r["kinds"] for t, r in rows.items() if r["kinds"]}, {"Data": ["added"]})
                    self.assertEqual(rows["Data"]["after"]["slide"], "p3" if top else "3")

    def test_a_math_font_that_prints_the_decimal_point_as_a_colon(self):
        deck(self.dir / "colon.pdf", self.edited(1, lines=["It rises by 6:1 percent, not by 12;480."]))
        for font, found in (("Helvetica", ["6.1", "12,480"]), ("none", [])):
            with mock.patch.object(compare_decks, "MATH_FONT_RE", re.compile(font)):
                words = compare_decks.read_deck(str(self.dir / "colon.pdf"))[1][1].words()
            self.assertEqual([w.text for w in words if w.kind == "numbers"], found)

    def test_the_words_of_a_page_are_read_once(self):
        # get_textbox reads the page again for each of the hundred links of a theme.
        deck(self.dir / "links.pdf", BASE)
        with mock.patch.object(pymupdf.Page, "get_textbox", side_effect=AssertionError):
            rows = compare_decks.slide_map(str(self.dir / "links.pdf"))
        self.assertEqual([b for r in rows for b in r["buttons"]], [
            {"button": "Details", "to": "A1", "page": 5}, {"button": "Back", "to": "2", "page": 2}])

    def test_slides_are_grouped_as_check_deck_groups_them(self):
        title, more = ["A short ride is worth more."], ["Rents rise with the speed."]
        plain = [slide(1, "Question", *title), slide(2, "Result", *title),
                 slide(2, "Result", *title, *more), slide(3, "Result", *title),
                 slide(1, "Backup", *title), slide(1, "Backup", *title, *more),
                 slide(2, "Backup", *title)]
        bare = [slide("", "", "One plain statement about trams.", *title),
                slide("", "", "One plain statement about trams.", *title, *more),
                slide("", "", "Another statement on something else entirely.")]
        broken = [slide("1 / 2", "Question", *title), slide("2 / 2", "Proof", *title),
                  slide("2 / 2", "Proof", *more), slide("2 / 2", "Proof", *title, *more)]
        nav = "".join(r"\headcommand {\beamer@framepages {%d}{%d}}" % pair + "\n"
                      for pair in ((1, 1), (2, 2), (2, 3), (4, 4)))
        for name, slides, nav, expected in (
                ("plain numbers, new count for backups", plain, "",
                 [(1, 1), (2, 3), (4, 4), (5, 6), (7, 7)]),
                ("no number and no title", bare, "", [(1, 2), (3, 3)]),
                ("frame breaks in the .nav", broken, nav, [(k, k) for k in (1, 2, 3, 4)]),
                ("no .nav", broken, "", [(1, 1), (2, 4)]),
                ("a .nav of another build", broken, nav.replace("{4}{4}", "{4}{9}"),
                 [(1, 1), (2, 4)])):
            with self.subTest(name):
                path = self.dir / "group.pdf"
                deck(path, slides)
                path.with_suffix(".nav").write_text(nav)
                here = [(s.pages[0] + 1, s.pages[-1] + 1)
                        for s in compare_decks.read_deck(str(path))[1]]
                with pymupdf.open(path) as doc:
                    there = [(s["first"], s["last"])
                             for s in check_deck.pdf_frames(doc, nav)]
                self.assertEqual((here, there), (expected, expected))

    def test_a_label_that_starts_like_an_automatic_name_is_kept(self):
        for name, own in (("figure-main", True), ("section-two", True),
                          ("figure.1", False), ("Navigation12", False),
                          ("Outline0.0.1.2", False), ("page.7", False)):
            self.assertEqual(not check_deck.AUTO_DEST_RE.match(name), own, name)

    def test_the_packet_never_replaces_a_source(self):
        new, source = self.dir / "new.pdf", self.dir / "talk.tex"
        deck(new, self.edited(1, title="Results"))
        source.write_text("the source")
        folder = self.dir / "folder.pdf"
        folder.mkdir()
        for target in (source, folder):
            code, _, err = run("compare_decks.py", self.dir / "old.pdf", new,
                               "--packet", target)
            self.assertEqual(code, 2, err)
            self.assertIn("name a new file", err)
        self.assertEqual(source.read_text(), "the source")
        packet = self.dir / "changes.pdf"
        for _ in range(2):              # the next round writes the same packet
            self.assertEqual(run("compare_decks.py", self.dir / "old.pdf", new,
                                 "--packet", packet)[0], 0)
        deck(new, BASE)
        _, out, _ = run("compare_decks.py", self.dir / "old.pdf", new, "--packet", packet)
        self.assertIn("from an earlier run", out)

    def test_the_packet_never_replaces_another_pdf(self):
        new, paper = self.dir / "new.pdf", self.dir / "paper.pdf"
        deck(new, self.edited(1, title="Results"))
        script_pdf(paper, SCRIPT)
        targets = [paper, self.dir / "old.pdf"]
        if (self.dir / "OLD.PDF").exists():       # a file system that ignores case
            targets.append(self.dir / "OLD.PDF")
        for target in targets:
            before = target.read_bytes()
            code, _, err = run("compare_decks.py", self.dir / "old.pdf", new,
                               "--packet", target)
            self.assertEqual((code, target.read_bytes() == before), (2, True))
            self.assertIn("name a new file", err)

    def test_the_shading_fits_pages_of_two_sizes(self):
        for name, size, number in (("a", (363, 272), 0.42), ("b", (454, 255), 0.24)):
            doc = pymupdf.open()
            page = doc.new_page(width=size[0], height=size[1])
            page.insert_text((22, 24), "Result", fontsize=14)
            page.insert_text((22, 200), f"Rents rise by {number} log points.", fontsize=10)
            doc.save(self.dir / f"{name}.pdf")
        run("compare_decks.py", self.dir / "a.pdf", self.dir / "b.pdf",
            "--packet", self.dir / "p.pdf")
        with pymupdf.open(self.dir / "p.pdf") as packet:
            words = [w for w in packet[0].get_text("words") if w[4] in ("0.42", "0.24")]
            shades = [d["rect"] for d in packet[0].get_drawings() if d["type"] == "f"]
        self.assertEqual((len(words), len(shades)), (2, 2))
        for word in words:
            self.assertTrue(any(abs(word[k] - shade[k]) < 2.5 for shade in shades
                                for k in range(4)) and any(
                shade.contains(pymupdf.Rect(word[:4]) + (1, 1, -1, -1)) for shade in shades), word)

    def test_map_gives_printed_numbers_and_targets(self):
        code, out, _ = run("compare_decks.py", "--map", self.dir / "old.pdf", "--json")
        self.assertEqual(code, 0)
        rows = {r["slide"]: r for r in json.loads(out)}
        self.assertEqual(list(rows), ["1", "2", "3", "4", "A1"])
        self.assertEqual(rows["2"]["buttons"], [{"button": "Details", "to": "A1", "page": 5}])
        self.assertEqual([r["backup"] for r in rows.values()], [False] * 4 + [True])

    def test_usage_errors_exit_2(self):
        old, new = self.dir / "old.pdf", self.dir / "new.pdf"
        deck(new, BASE)
        for args, says in (([old, old], "same file"), ([old, self.dir / "none.pdf"], "no such"),
                           ([old], "AFTER.pdf"), ([old, new, "--allow", "colour"], "--allow takes"),
                           ([old, new, "--slides", "77"], "no slide 77"),
                           (["--map", old, "--slides", "2"], "--map lists one deck"),
                           ([old, new, "--packet", old], "name a new file"),
                           ([old, new, "--packet", self.dir / "no" / "x.pdf"], "name a new file")):
            with self.subTest(args=args):
                code, _, err = run("compare_decks.py", *args)
                self.assertEqual(code, 2)
                self.assertIn(says, err)


class CheckNumbers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.deck = self.dir / "deck.pdf"
        deck(self.deck, [
            slide("1 / 2", "Result", "Rents rise by 0.42 log points, or 24%.",
                  "Sales fall by 3.7 percent among 12,480 firms.",
                  "See Table 7.9; sample of 2019, 11 origins."),
            slide("2 / 2", "Conclusion", "Rents rise by 0.62 log points."),
        ])

    def check(self, paper, *args, name="paper.tex"):
        (self.dir / name).write_text(paper, encoding="utf-8")
        code, out, err = run("check_numbers.py", self.deck, self.dir / name, "--json", *args)
        self.assertEqual(code, 0, err)
        data = json.loads(out)
        return {s["slide"]: [n["number"] for n in s["numbers"] if not n["places"]]
                for s in data["slides"]}, data

    def test_whole_numbers_the_paper_never_prints(self):
        deck(self.deck, [slide("1 / 1", "Data", "We study 49 towns, 171 markets and 18204 visits.", "Table 12: rents rise by 0.42.", "Oslo, 16 April, and Rome, May 28.", "666664 777775")])
        for paper, missing in (
                ("52 towns, 180 markets, 18{,}204 visits; 0.42 (0.171), mean 2.49", {"49", "171"}),
                ("52 towns, 180 markets, 18,204 visits and 3,171 or 49{,}300 homes; 0.42", {"49", "171"}),
                ("49 towns, 171 markets, 18\\,204 visits; 0.42", set()),
                ("Forty-nine towns, $T \\in \\{100,171,200\\}$, 18204 visits; 0.42", set()),
                ("$[49,171]$ and 18204 visits; 0.42", set()),
                ("49 towns. All 171 markets had 18,204 visits; 0.42", set()),
                ("49.0 towns, 171 markets, \\num{18204} visits; 0.42", set())):
            with self.subTest(paper=paper):
                _, data = self.check("\\begin{document}" + paper + "\\end{document}")
                self.assertEqual({n["number"] if isinstance(n, dict) else n for n in data["counts_not_in_paper"]}, missing)
        self.assertEqual(self.check("49,171,18204\n0.42,1,2\n", name="t.csv")[1]["counts_not_in_paper"], {})
        self.check("52 towns; 0.42")
        said = run("check_numbers.py", self.deck, self.dir / "paper.tex")[1]
        self.assertRegex(said, r"never prints 49 \(slide 1\).*Those below 10 and from 1900 to 2100 were not compared\.")

    def test_rounding_percent_and_thousands(self):
        missing, _ = self.check(
            "\\begin{document} We find 0.4183 in small towns, \\vspace{0.62em} a share "
            "of 0.243, a fall of $-3.68\\%$, "
            "and 12{,}480 firms. % 0.62\n\\end{document} 0.62")
        self.assertEqual(missing, {"1": [], "2": ["0.62"]})
        self.assertEqual(self.check("0.42, 24~\\%, 3.7, 12,480, 0.62")[0], {"1": [], "2": []})

    def test_a_bare_whole_number_proves_nothing(self):
        missing, _ = self.check("Page 24. Table 24. 0.42 3.7 12,480 0.62", name="p.txt")
        self.assertEqual(missing, {"1": ["24%"], "2": []})

    def test_a_table_file_and_a_number_without_zero(self):
        for name, text in (("t.csv", '"small",0.4183,-3.68\n"large","12,480",.62\n24.1%,1\n'),
                           ("t.txt", "We find .4183 and .62; 3.68; 12,480; 24.1%")):
            with self.subTest(name):
                missing, data = self.check(text, name=name)
                self.assertEqual((missing, data["paper_numbers"]), ({"1": [], "2": []}, 5))

    def test_a_share_and_a_percentage_are_two_numbers(self):
        deck(self.deck, [slide("1 / 1", "Result", "A share of 2.5% and an effect of 2.5.")])
        missing, _ = self.check("A share of 0.025.")
        self.assertEqual(missing, {"1": ["2.5"]})

    def listed(self, slides, paper, name="p.txt"):
        """The numbers that are not found, over all slides."""
        deck(self.deck, slides)
        return sorted(n for found in self.check(paper, name=name)[0].values() for n in found)

    def test_a_note_on_a_slide_with_many_views_is_read(self):
        for place in ("note", "footer"):
            pages = views(1, "Result", *"abcd", **{place: "Among 12,480 flats: 0.42."})
            self.assertEqual(self.listed([*pages, slide(2, "End")], "0.55"), ["0.42", "12,480"])
        # Also when it stands on every slide.
        pages = [slide(k, f"Slide {k}", "x", note="Clustered; s.e. 0.42.") for k in range(1, 7)]
        self.assertEqual(self.listed(pages, "0.55"), ["0.42"] * 6)

    def test_a_percentage_in_an_earlier_view(self):
        pages = [slide("1 / 1", "Result", f"Rents rise by {n} percent in {towns} towns.")
                 for n, towns in ((24, "small"), (31, "large"))]
        self.assertEqual(self.listed(pages, "We find 31 percent."), ["24 percent"])

    def test_numbers_joined_by_a_comma_or_a_slash(self):
        pages = [slide(1, "Result", "The ratio is 0.42/0.24, the interval (0.17,0.29) or [-1.5,0].",
                       "Shares are 24%/31%; see 3/18, 12/05/2026, 1,204,480 and 2,3.")]
        self.assertEqual(self.listed(pages, "0.55"), sorted(
            ["0.42", "0.24", "0.17", "0.29", "1.5", "24%", "31%", "1,204,480"]))
        self.assertEqual(self.listed([slide(1, "Result", "The effect is 0.17, not 0.29.")],
                                     "Effect & [0.17,0.29] \\\\", "p.tex"), [])

    def test_decimal_commas(self):
        pages = [slide(1, "Les loyers", "Les loyers augmentent de 4,1 % (0,214) dans 3,214 villes,",
                       "de 1,8 point ailleurs. Avec N(0,1), l'effet est 0,42, puis -0,3.")]
        shown = sorted(["4,1%", "0,214", "3,214", "1,8", "0,1", "0,42", "0,3"])
        right = "4,12~\\%, 0,2138, 3{,}214, 1,8, 0,1, 0,42 et $-0{,}3$"
        for name, text in (("p.tex", right), ("p.txt", right.replace("~\\", " ")),
                           ("p.csv", "4,12;0,2138;1,8\n0,1;0,42;-0,3;3,214"),
                           ("e.txt", "4.12 0.2138 3,214 1.8 0.1 0.42 0.3")):
            with self.subTest(name):
                self.assertEqual(self.listed(pages, text, name), [])
        # The parts of these numbers prove nothing.
        self.assertEqual(self.listed(pages, "1 %, 8.0, 3,1 %, 214.0, 42.0, 1,2"), shown)

    def test_what_a_comma_may_mean_is_said(self):
        def notes(*lines):
            deck(self.deck, [slide(1, "Result", *lines)])
            _, data = self.check("0.42 0.17 0.29 4.1 1.8 3,214", name="p.txt")
            text = run("check_numbers.py", self.deck, self.dir / "p.txt")[1]
            self.assertEqual("may be read wrongly" in text, not data["all_read"])
            return " | ".join(data["notes"])
        self.assertEqual(notes("The effect is 0.42 (0.17,0.29), with e in [0,1] and N(0,1).",
                               "See Tables 1,2 among 3,214 flats."), "")
        self.assertIn("4,1% (read as 4 and 1%)", notes("The effect is 0.42, or 4,1%."))
        self.assertNotIn("two ways", notes("L'effet est 4,1 % ou 1,8."))
        self.assertRegex(notes("L'effet est 4,1 % dans 3,214 villes."),
                         r"comma: 4,1% .* two ways: 3,214 \(read as 3214\)$")
        # Only numbers that really have two readings: 4,1 has one here.
        self.assertNotIn("two ways", notes("L'effet est 4,1 % ou 1,8, avant 0.42."))
        self.assertRegex(notes("Es sind 4,1 %, 0,35 und 0,62 von 18.204 oder 1.234.567 oder",
                               "3.214,5 Mieten; 0,29."),
                         r"two ways: 18\.204 \(read as 18204\)$")
        self.assertRegex(notes("We see 99 204 flats, 8 234 567 rents and 9 214.5 stops."),
                         r"two ways: 99 204 \(read as 99204\)$")
        self.assertIn("1.234.567 (not read)", notes("We see 1.234.567 rents, 0.42 of all."))
        self.assertEqual(notes("In 2019 204 flats; Journal, 92 505-541; 0.42 204 flats."), "")

    def test_thousands_apart(self):
        paper = "Among 18{,}204 flats, 1{,}234{,}567 rents, 3{,}214.5 and 0.42."
        for lines in (("Parmi 18 204 loyers, 1 234 567 et 3 214,5; 0,42.",),
                      ("Bei 18.204 Mieten, 1.234.567 und 3.214,5; 0,42.",),
                      ("Among 18'204 flats, 1'234'567 and 3'214.5; 0.42.",),
                      ("Among 18 204 flats, 1 234 567 and 3 214.5; 0.42.",)):
            right = [slide(1, "Result", *lines)]
            wrong = [slide(1, "Result", *(line.replace("18", "48").replace("3", "9", 1)
                                          .replace("1 2", "7 2").replace("1'2", "7'2")
                                          for line in lines))]
            with self.subTest(lines[0]):
                self.assertEqual(self.listed(right, paper, "p.tex"), [])
                self.assertGreaterEqual(len(self.listed(wrong, paper, "p.tex")), 2)
        # The same in the paper, as typed or with siunitx.
        pages = [slide(1, "Result", "Among 18,204 flats we see 1,234,567 rents.")]
        for paper in (r"\num{18204} and \num{1234567}", r"$18\,204$ and 1~234~567",
                      "18\u202f204 and 1\u2009234\u2009567"):
            self.assertEqual(self.listed(pages, paper, "p.tex"), [], paper)
        # The cells of a table row are numbers of their own.
        cells = [slide(1, "Result", "Rents", draw=lambda page: [
            page.insert_text((x, 120), text, fontsize=10)
            for x, text in ((30, "12"), (60, "204"), (90, "118"), (120, "0.42"))])]
        self.assertEqual(self.listed(cells, "0.42"), [])

    def test_each_file_is_read_in_its_own_style(self):
        english = [slide(1, "Result", "Rents rise by 4.1% among 18,204 flats, or 0.042.")]
        german = [slide(1, "Mieten", "Die Mieten steigen um 4,1 % bei 18.204 Mieten: 0,042.")]
        for pages, paper in ((english, "Um 4,1 % bei 18.204 Mieten: 0,042."),
                             (german, "By 4.1% among 18,204 flats: 0.042.")):
            self.assertEqual(self.listed(pages, paper), [])
            _, data = self.check(paper, name="p.txt")
            self.assertIn("each is read in its own style", " ".join(data["notes"]))
        self.assertEqual(len(self.listed(english, "Um 4,7 % bei 18.304 Mieten: 0,047.")), 3)

    def test_percent_in_german_and_french(self):
        for line in ("Es sind 13 Prozent.", "Um 13 Prozentpunkte mehr.",
                     "Ce sont 13 pour cent.", "Soit 13 points de pourcentage."):
            pages = [slide(1, "Result", line)]
            with self.subTest(line):
                self.assertEqual(self.listed(pages, "We find 13 percent."), [])
                self.assertEqual(len(self.listed(pages, "We find 12 percent.")), 1)

    def test_units_and_exponents(self):
        def found(line, paper, name="p.txt"):
            return not self.listed([slide(1, "Result", line)], paper, name)
        self.assertFalse(found("Spreads rise by 24%.", "Spreads rise by 24 bp."))
        self.assertFalse(found("Spreads rise by 24 bp.", "Spreads rise by 24 percent."))
        self.assertTrue(found("Spreads rise by 24 bp.", "Spreads rise by 24.1 basis points."))
        self.assertTrue(found("Spreads rise by 24%.", "The share is 0.241."))
        self.assertFalse(found("Rents rise by 4.2%.", "b,p\n0.0113,4.2e-05\n", "p.csv"))
        self.assertTrue(found("The value is 0.000042.", "b,p\n0.0113,4.2e-05\n", "p.csv"))

    def test_a_math_font_that_prints_the_point_as_a_colon(self):
        deck(self.deck, [slide(1, "Result", "4:31% of 12;480")])
        with pymupdf.open(self.deck) as doc:
            for font in doc[0].get_fonts():
                doc.xref_set_key(font[0], "BaseFont", "/CMMI10")
            doc.save(self.dir / "math.pdf")
        self.deck = self.dir / "math.pdf"
        missing, _ = self.check("We find 4.31% among 12,480 flats.", name="p.txt")
        self.assertEqual(list(missing.values()), [[]])

    def test_cannot_run(self):
        empty = self.dir / "empty.txt"
        empty.write_text("no number here", encoding="utf-8")
        locked = self.dir / "locked.pdf"
        with pymupdf.open(self.deck) as doc:
            doc.save(locked, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")
        for args, says in (([self.deck, empty], "no number"), ([empty, empty], "not a PDF"),
                           ([self.deck, self.dir / "none.pdf"], "no such file"),
                           ([self.deck, locked], "locked.pdf is password-protected"),
                           ([locked, self.deck], "locked.pdf is password-protected")):
            with self.subTest(args=args):
                code, _, err = run("check_numbers.py", *args)
                self.assertEqual(code, 2)
                self.assertIn(says, err)
                self.assertNotIn("Traceback", err)
                self.assertNotIn("scanned", err)


if __name__ == "__main__":
    unittest.main()
