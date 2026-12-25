# Contributing

Bug reports and improvements are welcome.

- **Bad slides are bugs.** If the skill produced an ugly, dishonest, or broken
  slide, open a ["Report a bad slide"](https://github.com/hanlulong/econ-slides-skill/issues/new?template=bad-slide.yml)
  issue with the `.tex` snippet or a screenshot. Remove anything confidential.
- **Small fixes** (typos, docs, checker false positives): open a pull request
  directly.
- **Behavior changes** (workflow steps, guides, themes, checkers): open an issue
  first, so that we can agree on the design.
- **Run the tests** before a pull request that touches
  `skills/econ-slides/scripts/`, `themes/` or `templates/`:

  ```bash
  python3 -m unittest discover -s tests -p "test_*.py"   # a few minutes; tests that need TeX are skipped without it
  bash tests/run-tests.sh                                # everything, a few minutes
  bash tests/run-tests.sh --only glyphs,decks            # only these sections
  bash tests/run-tests.sh --list                         # the sections
  ```

  The full suite needs TeX Live and a `python3` that can import PyMuPDF. If
  PyMuPDF is in a venv, put that first on `PATH`:
  `PATH="$HOME/.venvs/econ-slides/bin:$PATH" bash tests/run-tests.sh`. The run ends
  with a list of what it could not test on your computer.

## Report a checker mistake with a small deck

A wrong or missing finding of `check_deck.py` is easiest to fix when it comes as a
deck. Add one `.tex` file to `tests/decks/`, and raise the number after `decks:` in the
`SECTIONS` line of `tests/run-tests.sh` by one for each engine the deck is built with.
Comments in the deck say what must be reported:

```latex
% case: engines pdflatex xelatex
% case: blockers none
\documentclass[aspectratio=169]{beamer}
...
\begin{frame}{Two lines on top of each other}
  % expect: text-overlap
```

`% expect: clean` means no finding on that slide, and `% expect: unseen` marks a fault
that no check sees yet. `tests/deck_cases.py` explains all the words. Use invented
content, never a slide from someone's unpublished paper.

## Add a check

A false alarm costs more than a missed fault, because people stop reading. Before you
propose a new check, run it on finished decks that their authors are happy with, and
report how many decks it flags and how many of those flags are wrong. A new check should
replace an old one or be worth more than one. Only a fault the audience would see may
block a deck; everything else is a prompt.

## Change a rule

A rule belongs in the skill if it helps every speaker who has that kind of slide or talk
(any talk, a theory paper, a discussion, one research design), whatever their topic and
habits, and if it gives its reason in a clause: the reason tells an agent what to do in a
case that nobody has listed. A rule that fits one paper, one venue, one person, or one word
belongs in that deck's plan or in `talk-preferences.md`. Most rules follow from the eight
principles in `SKILL.md`; say which one.

Each rule stands in one guide, and the others point to it. You may move a rule freely.
`tests/test_docs.py` fails when

- a rule stands in two guides, or a pointer leads nowhere;
- a stated limit differs from the checker;
- a script, or an option added after 0.3.1, is named in no guide;
- `SKILL.md`, or the reading for one job, grows past its limit.

To add a rule, shorten something else. If you reword a rule, its test may show as
skipped: update the pattern in the test.

## Before a release

1. The full suite passes, and so does CI.
2. `python3 tests/test_docs.py` passes with your own list of private words (names,
   places, and titles from unpublished work, one per line, kept outside the repository):
   `ECON_SLIDES_PRIVATE_WORDS=~/private-words.txt python3 tests/test_docs.py`.
3. If the `description` in `SKILL.md` changed, run the evals (`evals/README.md`). They
   cost money and run on your own account. If you skip them, the changelog says so.
4. The version is the same in `SKILL.md`, both `plugin.json` files, and `CHANGELOG.md`.
   The date is set in `CHANGELOG.md` and in the `\ProvidesPackage` line of each theme file.
5. After a change to a theme or to the sample talk, its PDFs, the two images in
   `docs/images/`, and the numbers in both READMEs are up to date.
6. Both READMEs say the same.

By contributing you agree that your contribution is licensed under the
[MIT License](LICENSE).
