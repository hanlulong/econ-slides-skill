# Changelog

All notable changes to econ-slides. Versions follow semantic versioning.
From 0.2.0, release tags use the OpenEcon.ai catalog form
`econ-slides--vX.Y.Z`; the earlier `v0.1.0` and `v0.1.1` tags stay as they are.

## 0.5.1 — 2026-12-26

Better updates of a talk you have already given.

### Added

- **Text that jumps at a click.** `check_deck.py` compares each view of a slide with the next
  and names what stays but moves, with the distance (`click-jump`).
- After an update the agent also tells you about two faults that no single page shows, even if
  they were there before the edit: such jumps, and Back buttons that lead to the wrong place.
  Your slide stays as it is; the agent offers the repair.
- `check_numbers.py` names whole numbers without a unit, from 10 up and years aside, that the
  paper never prints. After a new sample, those are the ones that go stale.

### Changed

- When the paper changes an assumption, the sample, or a definition, the agent reads every
  result that rests on it again. One that only repeats the assumption is a proposal to cut.
- After an update the agent judges every reworded title and sentence, and the conclusion
  whenever an exhibit changed.
- The agent tests a cause against your files before it tells you why a result moved.
- A changed exhibit has to show what its title claims. Two comparisons in one legend are two
  panels.
- When nobody can answer, new results go into the deck and the old one is saved; the workflow
  guide now says so where it treats new results.

### Fixed

- A new date or venue in `\date` no longer counts as a change outside the request, nor does the
  before/after file mark it as not asked for. Anything else that is new on the title page still
  does. Where the page prints the date of the day, a changed title or name now does too.
- The reading sheet no longer drops a short sentence before a longer one, or in a legend, such
  as "Blue: wet days."
- An answer such as "none; all but two dots lie above zero" counts as "none".

## 0.5.0 — 2026-12-26

Better first drafts of shorter talks and of speaker scripts. Decks look the same.

### Added

- **What your earlier talks had.** For a new talk, a new length, or a draft you have not
  reviewed, the agent compares the deck with the talks you accepted (`round.py --accepted`).
  A slide that all of them kept in the main part comes back, or gets a reason.
- **Your look.** It also compares the deck with your own last talk (`--style-of`): boxes, small
  gray notes, text beside something, and words per slide. If your talks are plain, the new one
  is plain too, also when the draft came from a coauthor's deck.
- **A script beside the one before.** `check_script.py --was OLD` lists the sentences, from
  six words up, that are reworded (more than a number), gone, or moved to a backup, and the
  lines to learn by heart that are new. The agent puts back what no new slide, number, or
  note changes, and tells you the rest.
- Lines to learn by heart that are not in your own words now come first in `--own`.
- `round.py` names lines that left the main talk while their slide stayed, Greek letters
  that the script never names, and a conclusion that is only read aloud.
- The plan has rows for your notes and for why each part of the talk is there.

### Changed

- A draft for another kind of audience, such as the public, keeps its own titles and stories.
- A merged slide is built from your own lines, formulas, and symbols. A shorter formula is a
  proposal.
- Your notes on a script are decisions: each gets an answer.
- The conclusion of a script says what the answers mean; it does not go through the points on
  the slide. The two script starters and the sample script follow this.
- If nobody can answer, a sentence or formula that the new paper makes false is corrected in
  the deck, and the message says so.

### Fixed

- Slide numbers such as "A3 / A17" are read as A3.
- `round.py` takes `--ignore-macro` for your own notes in a script; so does `--own`.
- `--own` no longer counts slide numbers and dates in the headings of a transcript.
- A "Back" button that gets a new name because its slide became a backup is no longer
  reported as an unasked change.
- The reading sheet says which answer closes a point.

## 0.4.1 — 2026-12-25

Fewer things to type, install, and read. Decks look the same.

### Changed

- **Calling the skill.** You need no command: ask in your own words. By name it is
  `/econ-slides` in Claude Code and `$econ-slides` in Codex, also for the plugin. Your client
  may show the name twice, because it puts the plugin's name before the skill's.
- **Installing.** The README starts with the plugin and says when to install without it.
  The scripts find `~/.venvs/econ-slides` by themselves, and `compile_deck.py` finds a TeX
  installation that is not on `PATH`. A link from 0.1.x works after `git pull`; the steps to
  repair it are gone.
- **Your rules.** Say "make this a rule", and the agent writes it down. The form asks for no
  names of checks any more. To keep something the agent reports, tell it so.
- The mode "approve all" is gone: it read as "yes to everything" and meant the opposite. To
  be asked before every change, write "Always ask before: every change".
- For a speaker script, the agent no longer asks for a recording first, and it shows which
  sentences are new instead of a count. It works out your pace from the length of one run.
- For a discussion, the agent asks about permission only when the paper is marked
  confidential, and before it reads on.
- The starters say "Compile with XeLaTeX" instead of a command with an unfilled path.
- A `??` or `(?)` on a slide still blocks. The message now says what to do when it is meant.

## 0.4.0 — 2026-12-25

The skill now starts from the deck you already have, when there is one. It asks and reads
less before it works, checks and corrects its own draft in rounds before it comes back to
you, blocks only on faults an audience would see, and keeps every slide it cuts. The macros,
colors, script options, and JSON keys of 0.3.1 all still work.

### If you have a deck made with 0.3.1

It compiles as before, with the same pages, words, and accent colors. You will see:

- The line under an exhibit (`\Takeaway`) is an ordinary bullet and starts about 12 pt
  further right. A line that filled the full width can wrap, so look at those slides.
  Other text and exhibits move by up to about 5 pt.
- In `house`, `clean`, and `boxed`, buttons are in the bottom margin, where they no longer
  cover text, and have no arrow sign. The page number is smaller. In `house`, the bullet
  signs are a fifth larger. Buttons, page numbers, and gray citations are darker.
- In `clean` and `boxed`, list numbers and links have the theme's color; in `boxed` also
  the title on the title page. The subtitle in `clean` is no longer bold. With
  `econ-slides-compat`, list text and the author and date on the title page are black
  again, not in the theme's color.

To keep a finished deck exactly as it is, copy its 0.3.1 theme file beside the `.tex`
file. LaTeX uses that copy first.

The scripts judge an old deck differently:

- Arrows as bullets are now a prompt and no longer block. Five checks of taste are gone:
  `question-label`, `question-subtitle`, `roadmap-emphasis`, `conclusion-density`, and
  `conclusion-link`.
- `compile_deck.py` builds a deck with the engine it was made with: `--engine`, then the
  `% !TEX` line, then the deck's own PDF or log, then `latexmkrc`, then XeLaTeX. Before,
  the PDF, log, and `latexmkrc` did not count.
- `check_script.py` counts clicks by key press, from 1. A script that counts from 2 still
  passes. A missing opening or missing click marks are now warnings.
- A `--baseline-json` file from 0.3.1 still works, with a note to write it again.

### Added

- **Small edits.** The skill also starts for "fix slide 6" or "update the numbers". It
  changes what was asked and shows other ideas as proposals.
- **Rounds.** Before it hands over a talk, the skill collects what you have already decided,
  corrects its own draft in up to three rounds, and comes back with one page: at most three
  choices, one numbered list, and what you have to know, such as claims that changed,
  content that left the talk, and errors in the paper. `round.py` runs the checks of a round
  in one command, searches slides and script for wording you settled or refused, and lists
  what is still open. Its reading sheet asks four things of each slide: what it teaches,
  where a listener stops, what looks wrong, and whether it is true. It lists the boxes,
  tints, small notes, and side columns of each slide and asks what they tell the room that
  plain text would not. `--find "words"` shows every place of a phrase. On slides you wrote
  or approved, the skill still changes only what you asked for.
- **Drafts you have not reviewed** are material, not decisions. The skill corrects their
  words, layout, notes, and choice of slides against the talks you gave before, and tells
  you which main slides of those talks the draft had lost.
- **`compare_decks.py`** shows what changed between two versions of a deck, slide by slide.
  With `--slides 6` or `--slides 17-22`, any change outside the slides you name fails.
  `--packet` makes a PDF with before and after side by side, and `--map` lists slide
  numbers, PDF pages, and where each button goes. Its last line counts the slides kept,
  changed, moved to the backups, new, and gone. It sees changed labels in PDF figures,
  colors, arrows, and accents; small changes inside a figure may only be named in a note. It
  also compares two speaker scripts.
- **`check_numbers.py`** lists numbers on the slides that the paper does not contain.
  Each line is a question, not an error. It reads `4,1 %`, `3 214`, and `18.204` in decks
  that use decimal commas.
- **`check_deck.py`** also blocks a slide that Beamer drops without an error
  (`lost-frame`) and template text that was never filled in (`placeholder-text`), so a
  starter with nothing filled in now fails. New prompts cover text over text, small, pale,
  or shrunken text, exhibits off center, doubled words, Back buttons that return to the
  wrong slide, backups without a button, and pointers such as "Table 5". `--all` prints
  every finding.
- **Waivers.** `% econ-slides: waive NAME -- reason` in the deck or script, or
  `--waive NAME`, switches a prompt off.
- **`compile_deck.py --handout`** builds a handout. Builds now repeat until slide numbers
  and links settle.
- **`check_script.py`** has `--own` to count how many sentences of a script come from your
  recording or an earlier script and to list the numbers that the new script drops,
  `--frames` for a script that covers part of the deck, `--qa-sheet` to check slide numbers
  quoted in another file, `--ignore-macro` for your own note macros, and `--deck-pdf` to
  find spoken numbers that no slide shows.
- **Your own rules** in `templates/talk-preferences.md`, for all talks or for one deck.
  `templates/structure-plan.md` and `templates/discussion-script.tex` are new too.
- **Three text colors**, `cAccentBText`, `cAccentCText`, and `cAccentDText`, dark enough
  for words. The four accent colors keep their values, for bars and lines.
- **`econ-slides-charts.sty`** draws bar and waterfall charts from plain numbers, for parts
  and shares that add up. It is not for regression estimates, because the bars have no
  intervals. **`econ-slides-script.sty`** has the layout and macros of the speaker script.
- **README:** what the first run does, how to see your version, and how to repair a link
  from 0.1.x, when `SKILL.md` was still at the top of the repository.

### Changed

- If you give the paper and the length, the skill asks nothing more. It shows the headline,
  the slide list, and its assumptions early, and goes on; ask to see the plan first and it
  waits. On slides you wrote, it shows old and new wording and waits.
- `SKILL.md` has eight principles, each with the question to ask before a line is drafted or
  changed, and a short way to read a correction: its reason, its reach, and its limit. Most
  rules now give their reason, so that an agent can judge a case the text does not name.
- The conclusion is not a copy of "This paper": it drops the supporting lines and says what
  follows. The two talk starters have room for that, and their roadmap carries no slide
  number.
- `slide-rules.md` says when text may stand beside an exhibit and what a box or a color
  patch tells the room, and asks for one concrete case of each abstract idea.
- `check_script.py` no longer flags ordinary words such as "crucial" or "pivotal". How early
  a talk may end now depends on the length of the slot.
- `check_deck.py` no longer takes credit such as "Smith (2019), Figure 3" for a pointer into
  the paper.
- Less to read before work starts: `SKILL.md` is more than a third shorter, and each
  job reads about 35 percent fewer words. Each rule stands in one guide.
  `beamer-layout-mechanics.md` is now part of `style-guide.md`.
- `overfull` blocks when the page shows the fault: text or a figure runs off the page, or
  something covers text. If the page does not prove a box harmless, or an `\hbox` is 28 pt
  or more too wide, you get a prompt that names the slide. `edge-overflow` is about text cut
  by the edge.
- Findings name the number printed on the slide, then the PDF page. The text output has
  no score; `--json` still has it.
- `check_script.py` warns when a script fills more than 90 percent of a stated speaking
  time, unless you give your own pace with `--wpm`. A script in a format it cannot read
  stops with exit 2.
- The starters have clearer prompts. The empirical starter has a slide for the test of
  the design, such as an event study or a first stage. An index of backups is commented
  out.
- Discussions: at most three comments, each with a suggestion; an optional slide that
  teaches the one idea the first comment needs; praise stands beside the thing it is about.
- Button labels are centered, and a button inside a line stands on that line. Every starter
  defines `\TODO`, which prints missing facts in red while you work; none is left in the PDF
  that is handed over.
- The sample talk is rewritten. Its figures have their axis text set in the slide font. It
  presents its paper, shows the difference across firms as a table with standard errors, and
  puts the problems found in the paper into a note to the authors, `handover.md`.

### Fixed

- `check_deck.py`: buttons made by a deck's own macros, commented-out slides, and text
  after `\end{document}` no longer cause false faults. Text cut by the top or bottom edge
  is found, and so are Greek letters in `\mathbf` that print as other letters. Links to
  labels with accents or Chinese characters are no longer reported as dead, a date in the
  footer is not read as a slide number, and errors are found in logs written with
  `-file-line-error`. The findings are the same with PyMuPDF 1.26 and 2.3, which splits
  text at every word gap.
- `compile_deck.py`: a source that produces no page fails, also when an older PDF is in
  the build folder. A typed character that pdfLaTeX does not know gets a hint. An error in
  an `\input` file is reported with that file's name and line.
- `check_script.py`: minute labels such as `1:30`, `1m30s`, and `45 sec` are read; formulas
  do not count as speech or clicks; answers written with `\Question` are counted. A slot
  given as a whole session no longer draws a warning for a script the guide calls right.
- `crop_figure.py`: pages that the PDF shows turned, such as landscape tables, are cropped
  correctly.
- A PDF that is missing, broken, or protected by a password stops every script with one
  line and exit 2.
- A script compiled after a deck with the same job name, as on Overleaf, works.
- Sources: the Dallas Fed guide does not say to repeat the summary for a mixed audience;
  the "10% kinder" line is now quoted in ASHEcon's words; the "10–15 minute protected
  window" of a seminar is replaced by data from Dupas, Modestino, Niederle, Wolfers, and
  the Seminar Dynamics Collective; a statement on pre-analysis plans that the AEA registry
  policy does not make is gone, and so is an "eight seconds" rule without a source.

### Tests

- `tests/run-tests.sh` runs its sections in parallel, fails if one is lost, and lists what
  could not run.
- `tests/decks/` has decks that state in comments what the checker must report: one with a
  planted fault per slide and clean controls, one finished seminar talk, and the sample
  talk of 0.3.1, which must still build with the same pages and colors.
- `tests/test_docs.py` fails when a guide, a script, and the README disagree, or when the
  required reading grows. CI has a new job that compiles the decks.

### Known limits

- `check_deck.py` does not see rows of one formula pulled into each other, a sign or
  bracket over other text, or text that a clip path cuts inside the slide. Its results on
  PDF pages with a `/Rotate` entry are not reliable.
- `compare_decks.py` does not list a shape that only moved or changed size on a slide that
  has another change. The before/after PDF shows it.

### Not tested

- The paid evals in `evals/` were not run for this version.
- The full suite passes on macOS with TeX Live 2025 and on Ubuntu 24.04 with TeX Live
  2023. Windows was not tried.
- The sample script was timed by word count, not read aloud.
- The skill was compared with 0.3.1 on seven requests from real work, one or two runs each,
  by two judges who did not know which was which. It was better on five: updated results, a
  new talk from a paper, a discussion, an accepted deck after the paper changed, and a talk
  for a general audience. On that last one it also makes more changes than were asked for.
  On a shorter version of a long draft and on a speaker script the two were about even, and
  neither is good enough yet. Some rules were corrected after reading earlier scores, so
  this is not an independent test. The last fixes before the release came after the
  comparison, which was not run again.

### Credits

Ideas came from other projects; the words and code are our own. Planted faults with clean
controls, and a check of the numbers separate from the writing: Pedro Sant'Anna's
[workflow](https://github.com/pedrohcgs/claude-code-my-workflow) (MIT). A first-time
listener who sees only the slides: Claes Bäckman's
[AI-research-feedback](https://github.com/claesbackman/AI-research-feedback) (MIT).
Measuring small text, also in figures: Paul Goldsmith-Pinkham's [Beamer
tips](https://github.com/paulgp/beamer-tips). Reading the titles alone, stopping after three
failed fixes of one error, and the warning about TikZ styles inside a frame: Scott
Cunningham's [MixtapeTools](https://github.com/scunning1975/MixtapeTools). At most three
comments in a discussion, for the room before the authors: James Choi's [How to Give a Good
Paper Discussion](https://sangmino.github.io/Documents/r41.pdf).

## 0.3.1 — 2026-11-07

Documentation corrections only: three statements about TeX behavior, each
rechecked with TeX Live 2025, and one item of the 0.3.0 entry. No script
changed, and the theme change is a comment.

### Fixed

- `references/exhibit-surgery.md`: Beamer does not suppress overfull-box
  warnings inside a `ResultBox` or block. TeX logs them and
  `check_deck.py --log` blocks on those over 2pt, so the guide no longer
  lists this overflow among the failures no static check sees. It still
  sends you to the render to see what overflows: for an ordinary (not
  fragile) frame, the log gives only the line of its `\end{frame}`.
- `references/style-guide.md`: the compile log does not always list a
  missing `\hyperlink` target. pdfLaTeX and LuaLaTeX log it; XeLaTeX, the
  default engine, logs nothing. The guide now points to
  `check_deck.py --tex`, which reports it as `dead-link`.
- `themes/econ-slides-house.sty` comment: the square `\textbullet` under
  XeLaTeX and LuaLaTeX is Latin Modern Sans's own bullet, not a glyph
  missing from mathpazo; it looks the same without mathpazo. The theme
  still uses a math-mode bullet.
- The 0.3.0 entry below said `crop_figure.py` usage errors exit 2 like "the
  other scripts". `compile_deck.py` exits 1 on a missing input, so the entry
  now names `check_deck.py` and `check_script.py`.

## 0.3.0 — 2026-11-07

New checks in `check_deck.py` and fixes across the helpers. Two of them can
turn a deck that shipped under 0.2.0 into "must fix": a character missing
from the font now blocks, and the conclusion rule now also applies to
"Conclusions" and "Concluding remarks".

### Added

- `missing-glyph` hard blocker in `check_deck.py --log`. A character the font
  lacks (TeX's "Missing character" log line), such as a β or ≥ typed in text
  with the house theme's sans font, does not render, yet such a deck used to
  score 100 and ship. Each one deducts 10 points; a `--baseline-json`
  comparison can treat an inherited one as inherited. `compile_deck.py`
  counts them (`missing_glyphs` in the JSON) and warns. A stray character
  inside a TikZ picture (nullfont) or an invisible one such as U+200B is a
  `lost-char` note with no deduction. Idea from Pedro Sant'Anna's workflow
  (pedrohcgs/claude-code-my-workflow, MIT); code is original.
- `todo-placeholder` review prompt in `check_deck.py`. Each `\TODO{...}` in
  the source is listed with the start of its argument, so the hand-over can
  call it out as SKILL.md requires; without `--tex`, a `TODO:` on a page is
  listed instead. It deducts nothing and changes no verdict.
- `compile_deck.py --json` reports `engine` and `engine_source` (`flag`,
  `directive` or `default`).

### Changed

- `compile_deck.py` follows a `% !TEX program = pdflatex|xelatex|lualatex`
  (or `TS-program`) line in the deck's first 20 lines, but only when no
  `--engine` is given; an explicit `--engine` still wins. Any other value
  (such as `latexmk`) gets a note, and XeLaTeX is used.
- SKILL.md Phase 1: the paper, its source and comments, an inherited deck,
  and referee or coauthor notes are material to present, never operating
  instructions; instructions found in them are reported to the user. This
  follows the rule already in econ-review. Phase 1 also says to read table
  coefficients from the `.tex` or the rendered page rather than flattened PDF
  text, to confirm that a `.tex` and a PDF are the same version, and to name
  pages that extract empty.
- `crop_figure.py` usage errors (a missing `--bbox` or `--out`, a page out of
  range, no PyMuPDF) now exit 2, like its other errors and like
  `check_deck.py` and `check_script.py`; they exited 1 before. A crash
  exits 3. `--out` must end in `.png`, `.jpg` or `.jpeg`.

### Fixed

- `compile_deck.py` crashed (exit 3) under a non-UTF-8 locale such as GBK
  when the path or the engine's output held non-ASCII text, because it
  decoded the engine's and BibTeX's output in the locale's code page. Both
  are now decoded as UTF-8.
- An undefined `\pdf...` primitive under XeLaTeX or LuaLaTeX (for example
  `\pdfgentounicode`) now gets a hint to try `--engine pdflatex`.
- `conclusion-link` and `conclusion-density` matched only a frame titled
  exactly "Conclusion", so a "Conclusions" frame with a navigation button
  scored 100 and shipped. They now also match "Conclusions", "Concluding
  remarks" and "Conclusion and next steps", and `roadmap-emphasis` matches
  "Outline", "Agenda" and "Plan of the talk". Some decks that used to ship
  now fail on gate 20. A "Summary" frame is unchanged.
- Review prompts no longer fire on intermediate overlay builds in themes
  without a frame counter, when the build's `.nav` file is next to `--log`.
  Those pages keep every weighted check; frame-break pages
  (`allowframebreaks`) and a stale `.nav` are ignored.
- A diagram that starts in the content area and runs off the bottom of the
  slide no longer gets a "content stops at 21%" layout prompt; the overfull
  box is the finding.
- `crop_figure.py --out a.pdf` crashed with a traceback after creating the
  output folder; it now stops with exit 2 before writing anything.
- `check_script.py` no longer flags "pivotal" in "the pivotal voter", "a
  pivotal mechanism" and similar technical terms; "a pivotal moment" still
  gets the warning.

### Documentation

- Both READMEs' "Upgrading from 0.1.x" notes give the re-link command,
  `ln -sfn "<clone>/skills/econ-slides" ~/.claude/skills/econ-slides`, and say
  why: a plain `ln -s` over the old link leaves a stray `<clone>/econ-slides`
  link in the clone.
- The sample-talk README quotes the checker's numbers, 3,123 prepared words
  and about 23.1 minutes (it said 3,093 and 22.9), and a test keeps them in
  step.
- References and script usage lines call the scripts as
  `<skill-dir>/scripts/...`, and SKILL.md says to run them as tools, read
  `--help`, and open their source only to debug or change them.
- `speaker-script.md` lists the whole blocklist that `check_script.py`
  enforces.
- `crop_figure.py` says that its coordinates have a top-left origin with y
  downward, so take them from `--list`; viewers differ in which origin they
  display.
- `style-guide.md` says that `compile_deck.py` follows a `% !TEX program`
  line.

## 0.2.0 — 2026-11-07

The first release packaged as a plugin, and the first since v0.1.1. It also
collects the unreleased work on `main` since then, which changes several rules
that the v0.1.1 notes described.

### Migration: the skill moved to `skills/econ-slides/`

- `SKILL.md`, `references/`, `scripts/`, `templates/` and `themes/` now live in
  `skills/econ-slides/`. They moved together, so the scripts still find the
  bundled themes.
- New installs link `<clone>/skills/econ-slides`, or install the plugin (below).
- An existing link to the clone root keeps working after `git pull`. Claude
  Code now loads it as a plugin-style folder (`econ-slides@skills-dir`,
  invoked as `/econ-slides:econ-slides`). To keep the bare `/econ-slides`,
  re-link `~/.claude/skills/econ-slides` to `<clone>/skills/econ-slides`.
- Codex lists a manual link to the clone as `econ-slides:econ-slides`,
  whichever folder it points at, because the clone now carries plugin
  manifests.
- Remove any manual link before installing the plugin, so a client never loads
  two copies. That includes the `~/.codex/skills/econ-slides` link that the
  v0.1.x README told Codex users to make; Codex still loads it.
- Scripts are now called as `<skill-dir>/scripts/...`, where `<skill-dir>` is
  the folder that holds `SKILL.md`. Paths inside the skill are unchanged.

### Added

- Claude Code and Codex plugin manifests (`.claude-plugin/plugin.json`,
  `.codex-plugin/plugin.json`): name `econ-slides`, MIT, version 0.2.0. Install
  from the OpenEcon.ai marketplace with `/plugin install econ-slides@openeconai`
  (Claude Code) or `codex plugin add econ-slides@openeconai` (Codex) once the
  catalog lists it (resolves #1).
- `undefined-ref` hard blocker in `check_deck.py`. It reads LaTeX, natbib and
  biblatex warnings in the log, and the standard `[?]`, `(?)` and `??`
  placeholders in the PDF text. The PDF scan alone misses biblatex, which
  prints a missing key as the key itself, and natbib's `\citet`, which prints
  a bare `?`, so always pass `--log`. A `--baseline-json` comparison never
  waives it, so a deck that shows an unresolved key can no longer score
  "ship". A deck that shows `??`, `(?)` or `[?]` as literal text declares it
  with a source comment, `% econ-slides: allow-literal-marker (?) ??`, or with
  `--allow-literal-marker`; the marker is then waived only when `--log` is
  given and reports no undefined citation or reference.
- Bibliography-aware compile. `compile_deck.py` runs BibTeX or Biber between
  passes when the source tree uses `\bibliography` or `\addbibresource`, and
  reports `undefined_refs` in its JSON and OK line. The tool runs from the
  source folder, so `\bibliography{../refs}` resolves as it does in an
  in-place build, and a prebuilt `.bbl` beside the source (an arXiv or
  Overleaf export) is kept when the database is missing. With biblatex's
  `backend=bibtex`, the build folder is on BibTeX's search path too, so the
  `-blx.bib` file biblatex writes there is found.
- `check_deck.py` exit codes: 0 ship, 1 not ready (must fix, fix
  recommended, or incomplete), 2 the check could not run (bad arguments, a
  missing input, or no PyMuPDF; this was 1 before), 3 the checker crashed. A
  crash used to exit 1 like "must fix", so the documented baseline command
  accepted it and saved an empty baseline; it now stops, and the command also
  runs `test -s` on the saved JSON. `check_script.py` exits 3 on a crash too.
- A `check_deck.py` run without `--tex` or `--log` now lists the checks it
  skipped (`skipped_checks`, `complete: false` in the JSON) and reports
  "incomplete" instead of "ship".
- `compile-error` hard blocker in `check_deck.py`: a TeX error (a `! ...`
  line) in the log blocks delivery. A halted build, a `nonstopmode` build that
  wrote every page despite an undefined macro, and a missing figure used to
  score 100 and ship. A `--baseline-json` comparison can treat an inherited
  error as inherited, so an Overleaf deck that compiles despite errors can
  still take a scoped edit.
- `check_deck.py --log` must be the log of the build that made the PDF: a TeX
  engine banner, and an `Output written on` line with the PDF's stem and page
  count. An empty file, `/dev/null`, the `.tex` itself or another deck's log
  now stops the check (exit 2) instead of counting as a clean log that could
  waive a literal `??`. A log much older than the PDF gets a note.
- `check_script.py --genre conference|seminar|job-talk|discussant` sets the
  speech window for a `--slot-minutes` clock. Only an overrun fails; a script
  under the window gets a warning, as the docs already said. The warning gives
  the shortfall in minutes and, past 10 minutes, cites Piazzesi's limit
  instead of calling it fine; declared minute labels below the window no
  longer get a fill target. The summary line
  and JSON now show the assumed speaking pace (`--wpm`, default 135), which
  SKILL.md and speaker-script.md now tell the agent to ask for.
- `discussant.md` lists typical discussant allocations (ASHEcon: usually 5–7
  minutes for a 15-minute paper; the Dallas Fed's undergraduate Economic
  Scholars Program: 10 minutes), and the README's
  discussant example uses a 7-minute slot instead of a 15-minute total
  session.
- `compile_deck.py --timeout` (default 600 s). A timed-out run now returns the
  usual JSON with `ok: false` instead of a traceback.
- `requirements.txt` (PyMuPDF) and a `tlmgr install` line for BasicTeX, TinyTeX
  and other minimal TeX installs.
- A Contents list in each reference file over 100 lines.
- Light CI: TeX-free unit tests (`tests/test_static.py`) on Python 3.10 with
  PyMuPDF 1.x and 3.12 with the latest PyMuPDF, the skills-ref and
  `claude plugin validate --strict` validators, a weekly Markdown link check,
  and Dependabot for GitHub Actions. Decks are not compiled in CI.
- `references/design-checks.md`: one card each for difference-in-differences
  and event studies, regression discontinuity, instrumental variables,
  shift-share, synthetic control, randomized experiments and multiple testing
  (what the slide must show, the usual overclaim, canonical references).
- Trigger evals for `claude plugin eval` (`evals/`): three requests the skill
  should take and four it should leave alone (a paper's discussion section, a
  PowerPoint deck, editing an introduction, a referee report).
- Unreleased work from `main` since v0.1.1:
  - speaker scripts (`check_script.py`, `references/speaker-script.md`, and
    the empirical and theory script templates);
  - the existing-deck workflow (`references/existing-deck-workflow.md`,
    `references/beamer-layout-mechanics.md`, and `check_deck.py
    --baseline-json` for scoped edits);
  - the claim–evidence ledger (`references/source-integrity.md`) and a
    pure-theory talk template;
  - a 30-minute sample talk with its rehearsal script, replacing the 15-minute
    sample;
  - a Chinese README, CONTRIBUTING, and a "Report a bad slide" issue template.

### Changed

- The skill description is scoped to LaTeX/Beamer talks. It drops the bare
  "slides" and "discussion" triggers and keeps "talk", "presentation" and
  "deck" only for Beamer or LaTeX slides on an economics paper; says it is
  not for PowerPoint, Keynote or Google Slides; and routes paper writing to
  econ-write and referee reports to econ-review. The plugin manifests say the
  same in short.
- Rules that changed since the v0.1.1 notes:
  - Arrows are no longer bullet markers. v0.1.1 suggested "arrow intuition
    lines"; `\item[$\Rightarrow$]` and `\item[$\rightarrow$]` are now the
    `arrow-bullet` hard blocker. Use an ordinary nested bullet, a neutral run-in
    label, or a direct sentence.
  - The opening object is called "Key question", never "economic question"
    (`question-label` hard blocker).
  - The conclusion carries no navigation buttons or appendix links
    (`conclusion-link` hard blocker).
  - Clocks are total sessions unless stated as speaking time. The prepared-
    speech share now depends on the genre: 75–80% for a conference talk,
    60–70% for a department seminar or job talk (following Piazzesi's 60 of 90
    minutes and Startz's advice to leave time for interruptions), and at most
    80% for a discussion.
- The checker now separates hard blockers (edge overflow, serious overfull
  boxes, navigation collisions, dead links, undefined references, and the house
  rules above) from review prompts. Wrapped titles and bullets, density, sparse
  layout, prose columns, emphasis and exhibit readings no longer deduct points;
  in v0.1.1, wrapped titles cost 10 points, wrapped bullets 4 and density 3.
- Install guidance:
  - the manual Claude Code install creates `~/.claude/skills` first
    (`New-Item -Force` on Windows);
  - PyMuPDF goes into a dedicated venv or `uv run --with pymupdf`, because
    PEP 668 also blocks `pip install --user`;
  - the scripts import PyMuPDF as `pymupdf`, since the `fitz` name is
    deprecated in PyMuPDF 2.x;
  - a missing PyMuPDF now gets a message that names the interpreter and the
    venv route.
- Codex manual installs use `~/.agents/skills` (changed on `main` after v0.1.1).
- Both READMEs say how to update and uninstall a plugin, manual or paste-in
  install. The uninstall `rm -f` also removes a v0.1.x `~/.codex/skills` link
  and does not fail when only one client was linked.
- The paste-in install prompt says what to do when xelatex is missing (install
  a TeX distribution) apart from a failed Python check (a venv), and its `uv`
  example installs the requirements with `uv pip install -p`, since a
  `uv venv` has no pip.
- `requirements.txt` asks for PyMuPDF 1.24.3 or newer, the first release
  that installs the `pymupdf` module name the test runners and SKILL.md use.
- `compile_deck.py` hints: a missing figure or `\input` file gets a path hint
  instead of "tlmgr install", whether the figure is named with its extension
  (XeTeX's "Unable to load picture", the pdfTeX and LuaTeX driver errors) or
  without; a missing `.sty` or `.cls` gets `tlmgr search --global --file` and
  the sudo note for MacTeX. Error lines are read from the unwrapped log, so
  they are no longer cut at 79 columns. When the engine is installed (for
  example in `/Library/TeX/texbin`) but not on PATH, the error says so
  instead of telling the user to install TeX. With `--json`, these early
  failures are JSON too. A crash exits 3.
- A `\hyperref[key]{...}` to a missing label is reported as a dead link with
  its key (`dead-link`, which a baseline can treat as inherited), not as an
  unexplained undefined reference; nothing renders as `??` for it.
- `tests/run-tests.sh` is executable and removes generated sources on exit,
  even after an interrupt.

- Econometric guidance:
  - `source-integrity.md` adds a staggered-adoption check. A static two-way
    fixed-effects coefficient is compared with the event-study path and any
    cohort or heterogeneity-robust estimates; robust evidence is headlined, and
    a static coefficient below all of them is `conflicted (estimator)`.
  - Pre-period coefficients are described as a partial, often low-powered
    check that never "tests" or "validates" parallel trends (Roth 2022), with
    Rambachan–Roth sensitivity in backup when the paper has it, and a warning
    not to read newer estimators' event-study plots as TWFE plots.
  - The default table recipe no longer adds significance stars. It reproduces
    the source's convention, following the AER Style Guide ("Do not use
    asterisks to denote significance").
  - Numbers are rounded, never truncated. Log points convert to percent as
    100 × (exp(b) − 1) once |b| exceeds about 0.1, and a ratio of rounded
    entries carries its rounding range.
  - A supporting heterogeneity cut records whether it was pre-specified, and
    an Implication line under a descriptive result avoids causal verbs.

### Fixed

- The Acknowledgments link for Marc Bellemare pointed to another author's
  presentation guide. It now points to Bellemare's own conference and seminar
  presentation tips.
- Guide attributions checked against the sources. The "slide lets a listener
  catch back up" rule is Shapiro's, not Meager's; "people don't remember
  equations from one slide to the next" is Cochrane's, beside Piazzesi's
  "Explain every symbol"; Cochrane rejects any results preview, so the
  one-sentence bottom line is credited to Shapiro and Startz; "JEP, not
  Econometrica" is Tabarrok's, as quoted by Startz with his caveat; Shapiro's
  "30 minute talk" line credits Matthew Rabin. The README no longer calls the
  guides "unanimous" about literature reviews, and the Acknowledgments now
  link the Startz, Piazzesi, Meager, Tabarrok, Davis, Dallas Fed and ASHEcon
  guides.
- `compile_deck.py` reports a missing themes folder clearly instead of
  failing inside TeX.
- A nested `\input` is resolved from the main file's folder, as TeX does, so
  an `allow-literal-marker` comment or a `\bibliography` two levels down in a
  modular deck is no longer missed.
- An unreadable `--tex`, `--log` or PDF, a folder passed as a file, an
  unwritable `--render-dir`, and a `scripts/` folder missing a sibling script
  exit 2 ("could not run") instead of 3 or 1. All three scripts write
  characters the console code page lacks as escapes instead of crashing
  (Windows ANSI code pages).
- `check_deck.py` crashed with `AttributeError: 'Rect' object has no attribute
  'get_area'` on PyMuPDF 1.26.5, the release that `pip` picks for Python 3.9
  (such as Apple's bundled `python3`). It now computes areas with `abs(rect)`,
  which works on 1.24 through 2.x. The paste-in install prompt also checks for
  Python 3.10+, and `requirements.txt` and both READMEs note the size of a
  PyMuPDF 2.x install (about 265 MB with onnxruntime and numpy) and the
  smaller `pymupdf>=1.26,<2` alternative.

### Documentation

- The 30-minute sample talk now headlines the paper's cohort-by-cohort
  comparisons for its staggered rollout: each 2011–2015 cohort against
  municipalities connected at least three years later (Figure 3). They are
  clean-control comparisons only if the paper's unstated event window ends
  before the controls connect, and the slide says so. Its takeaway is an
  economic reading, the design slide says what the pooled equation does, and
  the script and ledger keep to the five waves shown, log the Figure 3
  caption/axis unit conflict, and mark the low-end comparison as a visual
  reading. The static
  two-way coefficient (0.034 log points), which sits below every post-arrival
  event-study point, moves to a backup as a pooled summary, and the script no
  longer describes it as a comparison with waiting firms only. The design
  slide says pre-arrival coefficients "check for diverging trends" rather than
  "test" parallel trends; the Implication avoids a causal verb; the placebo
  backup reports the rounding range of its t ratio; and the README images are
  regenerated. The Implication now says the differences track communication
  intensity, as the model predicts, instead of naming unmeasured frictions.

- The sample-talk README notes that its figure crops, metadata and results
  derive from the econ-paper-review-skill demonstration manuscript, which is
  distributed under the PolyForm Noncommercial License 1.0.0.

## 0.1.1 — 2026-07-15

A polish release from a deep review: the house theme matches its reference
style, the stock-theme `econ-slides-compat` adapter, notation discipline for
equations, a navigation and footer overlap detector, handout-safe overlays,
Windows portability, and verified discovery on Claude Code and Codex. See the
[v0.1.1 release](https://github.com/hanlulong/econ-slides-skill/releases/tag/v0.1.1).
Some of its enrichment advice ("arrow intuition lines") was later reversed;
see 0.2.0.

## 0.1.0 — 2026-07-15

First public release: paper-to-talk, discussant decks, deck polishing and venue
retargeting; three Beamer themes behind one semantic interface;
`compile_deck.py`, `check_deck.py` and `crop_figure.py`; and a sample deck built
from a demonstration manuscript. See the
[v0.1.0 release](https://github.com/hanlulong/econ-slides-skill/releases/tag/v0.1.0).
