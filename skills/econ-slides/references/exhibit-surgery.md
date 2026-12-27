# Exhibits: tables, charts, figures, and their numbers

A paper exhibit serves a reader with time; a slide exhibit serves a listener who gets one
look.

## Contents

- Choose the form
- Numbers
- Regression table to slide table
- Decompositions and comparisons
- Figures
- The line under the exhibit
- Event studies and coefficient plots
- TikZ and pgfplots
- Check each new, redrawn, or cropped exhibit

## Choose the form

| The message is | Use |
|---|---|
| one estimate, or how it moves across specifications | a cut table (below), or a coefficient plot from exact values |
| a path over time, or an event | the paper's line or event-study figure |
| levels or shares of a few groups | bars, or a table small enough that you will mention most of its numbers |
| estimates for a few groups | a coefficient plot or a small table with standard errors. Bars only with intervals, which `econ-slides-charts.sty` cannot draw: a bare bar makes a noisy estimate look exact |
| parts that add up to a total or a gap | a form in which they visibly add up: a bridge, stacked bars, or a short table with a total row |
| two or three numbers | the numbers in large type, each with its unit and what it is compared with |
| words | a table only if the same short entry is compared across rows; otherwise text |

Three sources, in this order:

1. **The paper's exhibit:** as it is when it reads well at slide size; redrawn at
   slide size when its code and data exist; cropped when you have only the PDF.
2. **A native table or chart of numbers the paper reports.** This is a new form,
   not new evidence. Use it when the source table hides the message.
3. **A new figure** with anything else in it: only when the first two and a plain sentence
   fail, and the author agrees.

## Numbers

- Tag every number where you type it: `0.034 (0.008) % Table 2, col 3, p.24`. If
  the project's code can write the slide table or the value macros, use that
  output with `\input`; hand-typed cells go stale.
- Round, never truncate, and never beyond what the source supports: 0.0247 to
  0.025 is fine, 0.024 to "about 0.04" is not. Any conversion is shown on the slide
  or in the source comment.
- Log points are not percent. The percent effect of a dummy is 100 × (exp(b) − 1) (Halvorsen
  and Palmquist 1980). Up to about |b| = 0.1 the difference is small; at 0.25 the effect is
  28%.
- Take significance and intervals from the source, not from rounded entries: 0.006
  with a standard error of 0.003 allows a t ratio anywhere from about 1.6 to 2.6.
- Never read an exact value off a plot. Describe its shape, or give a rounded range
  ("roughly 10 to 20 percent") and tell the author. In a title, summary, or conclusion the
  printed number stays. Two estimates of one thing: say why they differ where both first
  show.

## Regression table to slide table

1. Keep the estimate that carries the message and the columns needed to read it.
   The full table goes to a backup.
2. Keep its standard errors, N, the mean of the outcome, and any column that changes the
   reading, also an unwelcome one. Turn controls and fixed effects into Yes/No lines. Drop
   what you will not mention and nobody will ask about.
3. Column headers say what changes: `(1) OLS`, `(2) + Controls`, `(3) + Trends`.
4. Bold the key estimate; color it only if it belongs to a colored concept.
5. `booktabs`, no vertical rules, set as large as the slide allows. One note says what the
   parentheses are and how they are clustered. Keep the source's stars if it has them; never
   add any (the AER asks authors not to use them).
6. Too wide? Cut columns. `\resizebox` may shrink a table only while its text stays
   at `\footnotesize` or larger.

```latex
% All values are invented. Replace every one from the paper.
\begin{tabular}{lccc}
  \toprule
  & (1) OLS & (2) + Controls & (3) + Trends \\ \midrule
  Broadband $\times$ Post & 0.041 & 0.036 & \textbf{0.034} \\ % Table _, p._
                          & (0.009) & (0.008) & (0.008) \\ \midrule
  Controls & No & Yes & Yes \\
  N & 8,420 & 8,420 & 8,420 \\ \bottomrule
\end{tabular}
```

## Decompositions and comparisons

**A sum or a gap.** Name the parts you will talk about and net the rest into one, so that
they add up on screen; the full table goes to a backup. `themes/econ-slides-charts.sty`
draws bars and bridges and explains itself in its first lines.

**Two models, scenarios, or samples: baseline | alternative | difference,** so that
nobody has to subtract. First run the fairness test in `design-checks.md` §Models and
scenarios, which also says what the slide must show.

**Data | Model:** two value columns, moment by moment, targeted moments marked.

## Figures

- **Size first.** The standard slide is 160 × 90 mm, so a full-width figure is about 140 ×
  60 mm. Export at that size with 8 to 10 pt text, as a vector PDF on the slide's
  background, and include it without scaling. Displayed size = font size in the file ×
  displayed width / file width. Aim at table size; below 6 pt, redraw it or leave it out.
- **Slide version of a paper figure:** no title inside the image; larger markers and labels;
  labels on the lines, or a legend in the order of the lines where they run close together.
  Axis text says what is measured, for whom, and in which unit, without variable names or
  run codes, and what a higher value means if that is open. Leave out series and panels
  nobody will mention (on the author's slide, propose it), and the sentences that rest on
  them. Name every line, band, and mark that stays, as far as the source does, and ask for
  the rest. Save the plotting code under a new name, so the paper's figure does not change.
- **A series of figures** keeps the same colors, line styles, axis ranges, units, and
  order. Show or name the levels before a difference: a gap has no size without them.
- **PDF only:** crop with `<skill-dir>/scripts/crop_figure.py` (`--list`, then `--bbox`),
  keep axes, legend, and markers, and record page and panel. If its text is too small, take
  the cheapest step that works: enlarge it, give it the slide alone, ask for the plotting
  file; for a chart the talk rests on, set the axis text again in TikZ, at measured tick
  positions. Add a label or reference line only if the paper reports its value.
- One main exhibit per slide, centered, using most of the width. Crop inner white
  space before enlarging. Label panels only if you discuss both.
- If the room must still search for one cell or line, mark it on the slide.

## The line under the exhibit

- One line under the exhibit, or beside it, says what it means: size, intuition, or the one
  limit that changes the reading. An ordinary bullet will do; bundled themes have
  `\Takeaway{}`.
- Leave it out when the title already says it. It never repeats a cell, an axis, or the
  title.
- Scale a magnitude (one standard deviation, the actual policy change) only when that input
  is in the source. "Significant" is not a size.
- Standard errors stay in the exhibit. The line says in words how sure the result is when
  that changes the reading.

## Event studies and coefficient plots

- Zero line, treatment date, intervals, and a visible pre-period. State the base
  period and show it (t = −1) in a two-way fixed-effects plot.
- Say "no diverging trend before treatment", not "parallel trends hold". Staggered
  timing: use the card in `design-checks.md`.

## TikZ and pgfplots

- Draw a diagram only when the relation is the point.
- Compute any point that must lie on a curve (`\pgfmathsetmacro`). Give boxes a
  `text width` or minimum size. Do not use bare `scale=`: it leaves labels at full
  size. Keep labels 0.3 cm or more from lines and from each other (adapted from
  Scott Cunningham's MixtapeTools).
- Bar charts: `ybar` with `area legend` (the default legend draws two bars per
  entry), values as labels, and fixed axis limits in every step of a build.

## Check each new, redrawn, or cropped exhibit

1. Every plotted value, unit, date, and interval against the source.
2. The file alone at full size: clipped or overlapping labels, legend order, remains of
   covered parts. The deck uses or explains every name in it.
3. The slide at full size, every click: text size, centering, aligned panels, and
   whether the title's direction and any "largest" match what is plotted.
4. **If the title claims something, cover it: does the exhibit alone say it?** What it
   compares stands side by side; two comparisons in one legend (two groups under two
   policies) are two panels. If the author's design fails, keep it, updated, and propose the
   better page; in an edit of one or two slides only say so.
