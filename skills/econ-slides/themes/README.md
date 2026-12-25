# econ-slides themes

All themes share one set of macros, so a deck changes its look by changing one
line. New decks use `\documentclass[11pt, aspectratio=169]{beamer}`.

| Package | Look | Use it for |
|---|---|---|
| `econ-slides-house` *(default)* | No title bar, centered blue titles, Palatino math | Research talks and discussions |
| `econ-slides-clean` | Left titles over a thin rule, almost no color | Teaching, reading groups, a neutral look |
| `econ-slides-boxed` | Navy title bar | Your institution or your earlier decks use title bars |
| `econ-slides-compat` | Any stock or institutional Beamer theme; load it after `\usetheme{...}` | You already have a theme |
| `econ-slides-charts` | Add-on: bar and waterfall charts from number macros | Parts and shares that add up; not regression estimates |
| `econ-slides-script` | For the printed speaker script (`article` class) | `templates/*script.tex` |

An existing deck keeps its own theme and macros unless the user asks for a new
look.

**On Overleaf,** upload beside the `.tex` file: for a deck, the `.sty` of its theme,
`econ-slides-charts.sty` if the deck loads it, and `results.tex`; for a script,
`econ-slides-script.sty` and `results.tex`. No package needs another one.

## Colors

One color per concept through the talk, also in figures.

| Name | Hex | Use |
|---|---|---|
| `cAccentA` | 0072B2, blue | Anything: words, bars, lines |
| `cAccentB`, `cAccentC`, `cAccentD` | D55E00 vermillion, 009E73 teal, E69F00 amber | Bars, lines, areas. Too light for words. |
| `cAccentBText`, `cAccentCText`, `cAccentDText` | B85000, 008060, 956600 | Words, and any concept that is both in words and in a chart |
| `esGray` | 666666 | The lightest gray for words |
| `cGood`, `cBad` | as `cAccentC`, `cAccentB` | Bars, lines, areas |
| `cHighlight` | by theme | One term during a build |

## Macros for slides

| Macro | Meaning |
|---|---|
| `\KeyIdea{...}` | Bold, in the title color; at most one per slide |
| `\RunIn{Label:}` | Bold label at the start of a line |
| `\Takeaway[gap]{...}` | One ordinary bullet under an exhibit, also as `\TakeawayWithNav`; `gap` is `\ExhibitReadingGap` (default) or `\ExhibitReadingGapRoomy` |
| `\graycite{...}` | Small gray citation |
| `\PlaceNav{...}` | Buttons at the bottom right, below the text area |
| `\BackButton{label}` | Return button to `\hypertarget{label}{}`; with builds, `\hypertarget<2>{label}{}` returns to the last view |
| `\begin{ResultBox}[title]` | A framed proposition or single headline result |
| `\AuthorAffil{Name}{Institution}` | Title-page author block |
| `\AppendixStart` | Divider slide; pages after it count A1, A2, ... |
| `\Et` | Conditional expectation |

The charts and script packages explain their macros in their first lines.

## A deck made with 0.3.1, compiled with 0.4.0

It compiles as before, with the same pages, words and accent colors. Text and exhibits
can move by up to about 5pt. What you will see:

- **The line under an exhibit** is an ordinary bullet. It starts about 12pt further
  right. A line that filled the whole width can wrap: look at those slides.
- **Buttons** in `house`, `clean` and `boxed` sit in the bottom margin, not above the page number, where they
  covered text. Their label is centered, and a button inside a line stands on that
  line. The page number is smaller.
- Citations, page numbers and buttons are darker. In `house`, the bullet signs are a
  fifth larger.
- In `clean` and `boxed`, list numbers and links have the theme's color, not
  Beamer's blue; in `boxed` also the title on the title page. The subtitle in `clean` is no longer bold.
- With `econ-slides-compat`, list text and the author and date on the title page are
  black again, not in the theme color.

To freeze a finished deck, copy its 0.3.1 theme file (https://github.com/hanlulong/econ-slides-skill, tag
`econ-slides--v0.3.1`, folder `skills/econ-slides/themes/`) beside the `.tex` file:
LaTeX uses the copy in the deck's folder first.

## A house style for your institution

Write a small package that loads the institution's style and then
`econ-slides-compat`. Redefine after that only what should look different.
