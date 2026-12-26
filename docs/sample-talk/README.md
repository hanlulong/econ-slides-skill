# Sample talk

A complete author talk for a 30-minute conference session, made with this skill:

- the deck: [`conference-30min.pdf`](conference-30min.pdf), [source](conference-30min.tex)
- the speaker script: [`script.pdf`](script.pdf), [source](script.tex)
- [`results.tex`](results.tex): title, headline claims and numbers, shared by both
- [`structure-plan.md`](structure-plan.md): decisions, claims with their sources, slides
- [`handover.md`](handover.md): the note to the authors, with the problems found in
  their paper

The deck has ten numbered slides, a roadmap and five backups. The three figures are
the paper's, with the axis text set again in the slide font; the tables are cut to the
numbers the talk uses.

The script has 2,837 prepared words, about 21.0 minutes at 135 words a minute, pauses
included. That is a little under the 22.5 to 24 minutes that the skill plans for such a
session; questions fill the rest.

## The paper is fictional

The input was the demonstration paper *Broadband Expansion and Small-Firm Productivity*
from
[econ-paper-review-skill](https://github.com/hanlulong/econ-paper-review-skill/tree/main/docs/sample-review).
Its country, program, authors and data are invented, and it contains errors on purpose.
The figures and the numbers come from that paper, which is distributed under the
[PolyForm Noncommercial License 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0);
both repositories have the same author. The works in "Related literature" are real.

## What to look at

- **Slides 2 and 10** use the same macros for the claims, so the two slides cannot drift
  apart. Slide 10 leaves out the numbers and adds one line on what the findings change.
- **Slide 6** is the main result: each group of places against places connected at least
  three years later. The usual single regression is a backup, because with staggered
  timing it also uses connected places as controls (Goodman-Bacon 2021). The slide says
  nothing about the intervals in the figure, because the paper does not state their
  level; `handover.md` asks the authors for it.
- **Slide 7** shows that productivity was rising before broadband arrived. The title says
  so, once, and the talk does not call the estimates causal.
- **Slide 9** is a table cut to three estimates with their standard errors, and one line
  that says what they mean for two typical firms.
- **The script** follows one invented firm with ten people from the question to the last
  sentence. Gray passages can be skipped when time is short.

## Build it

From this folder:

```bash
python3 ../../skills/econ-slides/scripts/compile_deck.py conference-30min.tex
python3 ../../skills/econ-slides/scripts/compile_deck.py script.tex
python3 ../../skills/econ-slides/scripts/check_script.py script.tex \
    --deck conference-30min.tex --slot-minutes 30
```
