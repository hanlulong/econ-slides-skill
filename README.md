# Econ Slides Skill

**Turn your economics paper into a professional Beamer talk — one that would not embarrass you at a top seminar.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-ready-8A2BE2.svg)](#install)
[![Codex](https://img.shields.io/badge/Codex-ready-brightgreen.svg)](#install)
[![en](https://img.shields.io/badge/lang-English-red.svg)](./README.md)
[![中文](https://img.shields.io/badge/语言-中文-yellow.svg)](./README.zh-CN.md)

| The punchline slide | The main result |
|---|---|
| !["This paper" slide from a sample Beamer talk: two results with their numbers](docs/images/sample-punchline.png) | ![Main-result slide: productivity is higher in each of five rollout cohorts, with one line on what it means](docs/images/sample-mainresult.png) |

*From the sample talk, made from an invented paper: full [deck (PDF)](docs/sample-talk/conference-30min.pdf) and [speaker script (PDF)](docs/sample-talk/script.pdf).*

`econ-slides` is an Agent Skill for Claude Code and Codex. It turns a paper into
a talk and edits the deck you already have. It works from public advice by
economists, keeps your wording and your style, and checks the compiled PDF, not only
the source.

*Built for economics. Works for any research talk built on evidence, models, and regression tables.*

## What it does

- **Paper to talk.** Give it the paper and the length, from a few minutes to a
  90-minute seminar. You see the headline and the slide list before it drafts.
- **Edit your deck.** Shorten a title, update numbers after a re-run, add a
  backup slide, or check a deck before you present it. It changes what you asked
  for, shows other ideas as proposals, and keeps every slide it cuts. Say so if you have not
  reviewed a draft: it then corrects the draft against the talks you gave before.
- **New length or venue.** A 15-minute talk is not a 90-minute talk played fast.
  It starts from your deck and proposes what to keep, merge, or cut.
- **Discussant slides.** The paper in one fair slide, then two or three titled
  comments, each with a suggestion the authors can use.
- **Speaker script.** A printable script that follows the slides and their
  clicks, is timed against your slot, and has answers to likely questions.

## Install

You need Python 3.10+ and a TeX distribution with XeLaTeX (TeX Live, MacTeX, or MiKTeX).
If the Python package PyMuPDF is missing, the agent offers to install it.

Install the plugin from the [OpenEcon.ai marketplace](https://github.com/OpenEconAI/plugins).
In Claude Code:

```text
/plugin marketplace add OpenEconAI/plugins
/plugin install econ-slides@openeconai
```

For Codex, in a terminal:

```bash
codex plugin marketplace add OpenEconAI/plugins
codex plugin add econ-slides@openeconai
```

If you installed it earlier as a link, without the plugin, remove that link first or keep
it and skip the plugin (see "Update or uninstall"). With both, the skill loads twice.

Start a new session, then ask in your own words; no command is needed. To call the skill by
name, type `/econ-slides` in Claude Code or `$econ-slides` in Codex. The
[changelog](CHANGELOG.md) says what each version added and what changes in an older deck.

<details>
<summary>Update or uninstall</summary>

Start a new agent session after any of these steps.

**Plugin.** In Claude Code, type `/plugin`, open **Marketplaces**, then **openeconai**, and
turn on auto-update; the plugin then updates by itself. To update now, in a terminal:

```bash
# Claude Code
claude plugin marketplace update openeconai
claude plugin update econ-slides@openeconai

# Codex
codex plugin marketplace upgrade openeconai
```

`claude plugin list` or `codex plugin list` shows the version.

To remove it: `claude plugin uninstall econ-slides@openeconai` or
`codex plugin remove econ-slides@openeconai`.

**Linked copy (installed without the plugin).** Ask your agent to update econ-slides, or run
`git pull` in the clone; `ls -l ~/.claude/skills/econ-slides` (Codex:
`~/.agents/skills/econ-slides`) shows where it is. If the skill does not load after that, or
the folder is a copy and not a link, paste the install prompt below again.

To uninstall, remove the links, then the clone and `~/.venvs/econ-slides` if you
want:

```bash
rm -f ~/.claude/skills/econ-slides ~/.agents/skills/econ-slides ~/.codex/skills/econ-slides
```

On Windows, `cmd /c rmdir "$env:USERPROFILE\.claude\skills\econ-slides"` (the same
for `.agents` and an old `.codex`) removes a junction and leaves the clone alone; do
not use `Remove-Item -Recurse`.

</details>

<details>
<summary>Install without the plugin</summary>

For the Codex IDE extension, which has no plugins, or to get changes before they are
released. Use the plugin or a linked copy in a client, not both. Paste this into Claude Code or Codex:

```text
Install or update the econ-slides skill from
https://github.com/hanlulong/econ-slides-skill. If the econ-slides@openeconai
plugin is installed in this client, remove it first. Clone the repo to a stable
location, or git pull an existing clone, then link its skills/econ-slides folder
as an Agent Skill — into ~/.claude/skills/econ-slides for Claude Code and
~/.agents/skills/econ-slides for Codex (whichever of the two I use). Replace an
econ-slides link that is already there or in the older ~/.codex/skills; if you
find a copied folder instead, move it out of the skills folder.
Verify that xelatex is available, that `python3 --version` is 3.10 or newer,
and that python3 can import pymupdf (PyMuPDF). If xelatex is missing, tell me
which TeX distribution to install (MacTeX, TeX Live or MiKTeX). If the Python
version or the PyMuPDF check fails, create ~/.venvs/econ-slides with a Python
3.10+ and install the repo's requirements.txt there (for example
`uv venv -p 3.12 ~/.venvs/econ-slides && uv pip install -p ~/.venvs/econ-slides -r requirements.txt`).
Then confirm the skill loads.
```

Or do it by hand. Clone into a folder you will not move: the links point at the clone.

macOS / Linux:

```bash
git clone https://github.com/hanlulong/econ-slides-skill.git

# PyMuPDF, only if `python3 -c "import pymupdf"` fails: use a dedicated venv
python3 -m venv ~/.venvs/econ-slides
~/.venvs/econ-slides/bin/python -m pip install -r econ-slides-skill/requirements.txt

# Claude Code
mkdir -p ~/.claude/skills
ln -sfn "$(pwd)/econ-slides-skill/skills/econ-slides" ~/.claude/skills/econ-slides

# Codex
mkdir -p ~/.agents/skills
ln -sfn "$(pwd)/econ-slides-skill/skills/econ-slides" ~/.agents/skills/econ-slides
```

Windows (PowerShell; use `python`, not `python3`):

```powershell
git clone https://github.com/hanlulong/econ-slides-skill.git
# PyMuPDF, only if `python -c "import pymupdf"` fails: use a dedicated venv
python -m venv "$env:USERPROFILE\.venvs\econ-slides"
& "$env:USERPROFILE\.venvs\econ-slides\Scripts\python.exe" -m pip install -r econ-slides-skill\requirements.txt
New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.claude\skills" | Out-Null
New-Item -ItemType Junction -Path "$env:USERPROFILE\.claude\skills\econ-slides" -Target "$PWD\econ-slides-skill\skills\econ-slides"
New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.agents\skills" | Out-Null
New-Item -ItemType Junction -Path "$env:USERPROFILE\.agents\skills\econ-slides" -Target "$PWD\econ-slides-skill\skills\econ-slides"
```

The scripts find that venv by themselves. If PyMuPDF is in another environment, tell the
agent which Python to use. A fresh PyMuPDF 2.x install is about 265 MB; `pymupdf>=1.26,<2`
is smaller and also works.

On a minimal TeX (BasicTeX, TinyTeX, or another `scheme-basic` install), add the
packages that the themes, templates, and sample use (with `sudo` if your TeX tree
belongs to the system):

```bash
tlmgr install xetex beamer translator pgf xcolor appendixnumberbeamer booktabs \
  multirow threeparttable tcolorbox environ trimspaces needspace setspace \
  microtype mathpazo palatino fontname sansmathaccent koma-script
```

</details>

## Use it

Put your paper (PDF, plus the LaTeX source if you have it) in the working folder and ask:

```text
Use econ-slides to make a 30-minute conference talk from this paper, questions included, and a script.
Use econ-slides to make a 60-minute seminar talk from this theory paper.
Use econ-slides to turn last year's seminar deck on this paper into a 20-minute conference talk.
Use econ-slides: the title of slide 6 in talk.tex runs onto a second line. Shorten it.
Use econ-slides to update the numbers in talk.tex from the new Table 2, and list what changed.
Use econ-slides to check my slides. Do not change anything.
Use econ-slides to build my discussion of the attached paper. I have 7 minutes.
```

**The first run.** For a new talk, if your request names the paper and the length, it
asks nothing more. It shows you early the main finding in two or three wordings, the
slide titles, and its assumptions, and goes on; say "show me the plan first" and it
waits. It then checks its own draft in up to three rounds. It ends with one page: at
most three choices it needs from you and a numbered list of small proposals ("all but 4" is
an answer), then claims that changed or are its own words, content that left the talk,
errors it found in the paper, and what was not checked.

**The files.** The deck (`.tex`, `.pdf`, and its theme file); `results.tex`, with claims
and numbers used more than once; `structure-plan.md`, with decisions and sources;
`build/`, with temporary files; and the script if you want one. When it reworks a deck,
`old/<date>/` keeps the earlier version and `cut-frames.tex` the slides it cut.
Proposals for your own slides wait in a copy, `talk-proposed.tex`. If new results make
one of your sentences false, the whole update waits there, and your own file keeps the
old results until you decide. If nobody can answer, the update goes into your file with
that sentence corrected, and the message says so. For Overleaf, upload the `.sty` files,
`results.tex`, and the figures too.

**Unpublished work.** Your agent sends what it reads to its model provider. Check that
your coauthors, your data agreement, and the conference allow that, and whether you
must disclose the use of AI.

## What it checks

For a whole talk, the agent works in rounds. `round.py` builds the deck, runs
`check_deck.py` for faults an audience would see, and writes `build/reading.txt`. There the
agent answers for each slide, from its page image: what does it teach, where does a
listener stop, what looks wrong, is it true? The numbers on the slides are checked against
the paper in a separate pass. Where a slide has clicks, `check_deck.py` also compares each view
with the next and names what stays on the slide but moves. After a small edit, the agent looks
at the changed slides and their neighbors, and `compare_decks.py` shows whether any other slide
changed.

For a new or shorter talk, it also compares the draft with the talks you gave before:
which slides did all of them have, and how plain do your own slides look? For a script,
it lists the sentences of the old one, from six words up, that are reworded or gone.

### What blocks a deck

| Check | Fault |
|---|---|
| `compile-error` | a TeX error in the log |
| `missing-glyph` | a character the font lacks, such as a typed β |
| `undefined-ref` | an undefined citation or reference, or a visible `[?]` or `??` |
| `dead-link` | a button or link that leads nowhere |
| `lost-frame` | a slide that Beamer drops without an error |
| `edge-overflow` | text cut by the edge of the page |
| `overfull` | an overfull box you can see: text, a table, or a figure runs off the page, or something covers text, such as another column or the footer bar |
| `nav-footer-overlap` | a button over text at the bottom of the page |
| `placeholder-text` | template text that was never filled in |

Everything else is a prompt, such as small type, a long title, or a crowded slide.
Prompts never change the verdict. To switch one off, for one slide or for the whole deck,
tell the agent: "slide 9 may stay this full". It notes that in a comment in the source.

### What no check sees

A clean result is not approval. The checker cannot tell whether a number is right,
whether a label sits on an arrow, whether a figure shows what the title says, or
whether the talk is clear. Look at the pages, and rehearse.

## Change the style

The defaults keep the room on one thing at a time: titles short enough to read at a
glance, one column, a click only where the argument moves, and a conclusion that stays on
screen during the questions. A deck you already have keeps its own look.

**Your rules.** Say "make this a rule", and the agent writes your correction down for this
talk, or for all your talks if you say so. To write the list yourself, copy
[`talk-preferences.md`](skills/econ-slides/templates/talk-preferences.md) to
`~/.config/econ-slides/` for all your talks, or put it beside one deck: words to avoid,
columns, clicks, your speaking pace. What you say in the conversation always wins.

**The theme.** A finished deck changes its theme by changing one `\usepackage` line.

| Theme | Look | For |
|---|---|---|
| `econ-slides-house` *(default)* | No title bar, centered blue titles, Palatino math | Research talks and discussions |
| `econ-slides-clean` | Left titles over a thin rule, almost no color | Teaching, or a neutral look |
| `econ-slides-boxed` | Navy title bar | Your institution uses title bars |
| `econ-slides-compat` | Any stock Beamer theme, such as Madrid or metropolis | You already have a theme |

For the last one, write `\usetheme{Madrid}` and then `\usepackage{econ-slides-compat}`.
The [theme guide](skills/econ-slides/themes/README.md) lists the colors and macros and
says what changes in a deck made with version 0.3.1.

## Sample talk

The [sample talk](docs/sample-talk/) is for a 30-minute conference session. Its script
runs about 21 minutes, pauses included, and leaves the rest for questions. The folder has the
deck and the script (PDF and LaTeX), the plan, and the note to the authors about
problems found in their paper. The paper is invented; it comes from
[econ-paper-review-skill](https://github.com/hanlulong/econ-paper-review-skill).

## What's inside

<details>
<summary>Folders, guides, and scripts</summary>

```
skills/econ-slides/          the skill (link this folder for a manual install)
  SKILL.md                   the workflow, and which guide each job needs
  references/
    existing-deck-workflow.md  editing the author's deck, updates, revision rounds
    talk-structures.md         audience, length, and the path of a talk
    slide-rules.md             titles, wording, layout, type, color, clicks
    exhibit-surgery.md         slide tables, charts, figures, and their numbers
    source-integrity.md        claims and numbers against the paper
    design-checks.md           what DiD, RD, IV, shift-share, RCT and other designs must show
    discussant.md              discussions
    speaker-script.md          script, timing, rehearsal
    style-guide.md             files, links, Back buttons, handouts
  themes/                    three looks, an adapter for any Beamer theme, bar and
                             waterfall charts, and the script layout
  templates/                 optional starters, a plan, and your preferences
  scripts/
    round.py                 runs one round of checks and lists what is still open
    compile_deck.py          builds the deck and explains TeX errors
    check_deck.py            finds visible faults in the PDF
    check_script.py          compares a script with the slides and the script before, and times it
    compare_decks.py         shows what changed between two versions, slide by slide
    check_numbers.py         lists numbers on the slides that the paper lacks
    crop_figure.py           cuts a figure out of a PDF
tests/  evals/               the test suite, and prompts that should or should not start the skill
docs/sample-talk/            a sample deck, script, and plan
```

The scripts are plain Python and run without an agent; each explains itself with
`--help`. Any agent that can read `SKILL.md` can use the skill.

</details>

## What it does not do

- It does not write your paper, invent a number, or claim more than the paper
  shows.
- It does not make PowerPoint, Keynote, or Google Slides files.
- It does not add a literature-review section to the talk; it says what is new
  against the closest papers instead, because the room came for your result.
- Its PDFs have no accessibility tags. If your venue asks for an accessible
  file, plan a separate version.

## Related projects

- [econ-paper-review-skill](https://github.com/hanlulong/econ-paper-review-skill): referee reports. That skill judges the paper, this one presents it.
- [econ-writing-skill](https://github.com/hanlulong/econ-writing-skill): writing the paper in the first place.
- [awesome-ai-for-economists](https://github.com/hanlulong/awesome-ai-for-economists): the broader toolbox.

## Acknowledgments

The advice draws on public guides by
[Jesse Shapiro](https://shapiro.scholars.harvard.edu/notes-and-lectures),
[Rachael Meager](https://sites.google.com/view/rachaelmeager),
[Paul Goldsmith-Pinkham](https://paulgp.com/beamer_tips.pdf),
[John Cochrane](https://faculty.wcas.northwestern.edu/mdo738/teaching/cochrane.pdf),
[Dick Startz](https://www.econ.ucsb.edu/~startz/Guide_Job_Market_Presentations.pdf),
[Marc Bellemare](https://marcfbellemare.com/wordpress/10053),
[Monika Piazzesi](https://web.stanford.edu/~niederle/piazzesi.pdf),
[Alex Tabarrok](https://mason.gmu.edu/~atabarro/HowToGiveAGreatSeminar.pptx),
[Markus Goldstein and David Evans](https://blogs.worldbank.org/en/impactevaluations/making-short-presentation-based-your-research-11-tips),
[Donald Davis](https://www.columbia.edu/~drd28/SuccessfulPaperSeminar.pdf),
[Keith Head](https://blogs.ubc.ca/khead/research/research-advice/better-beamer-presentations),
[Shengwu Li](https://sangmino.github.io/Documents/r45.pdf) (theory talks), and
[Eric Zwick](https://www.ericzwick.com/public_goods/love_the_market.pdf) (job talks);
for discussions, [James Choi](https://sangmino.github.io/Documents/r41.pdf), the
[Dallas Fed](https://www.dallasfed.org/~/media/documents/educate/events/esp/tipsdiscussant.pdf),
and [ASHEcon](https://ashecon.org/activities/news/how-to-be-a-good-discussant).
The share of seminar time that questions take comes from a study by
[Dupas, Modestino, Niederle, Wolfers, and the Seminar Dynamics Collective](https://conference.nber.org/conf_papers/f170736.pdf).

Ideas for the checks came from [beamer-skill](https://github.com/Noi1r/beamer-skill)
(looking at the rendered pages),
[Pedro Sant'Anna's workflow](https://github.com/pedrohcgs/claude-code-my-workflow)
(quality gates, a separate check of the numbers, planted defects),
[Claes Bäckman's AI-research-feedback](https://github.com/claesbackman/AI-research-feedback)
(a first-time listener who sees only the slides), and Scott Cunningham's
[MixtapeTools](https://github.com/scunning1975/MixtapeTools) (placing labels in TikZ,
reading the titles alone). Text and code here are our own; the guides are linked, not
copied.

## License

MIT. See [LICENSE](LICENSE).

---

If this skill saves you a night before a seminar, star the repo so other economists find it. If it makes an ugly or wrong slide, open an issue. Bad slides are bugs here.
