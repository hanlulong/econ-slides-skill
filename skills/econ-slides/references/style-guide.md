# Files, title page, navigation, and handouts

Look things up here when you set up a deck or change its structure. Themes and their
macros are in `themes/README.md`. For an existing deck, its own setup wins
(`existing-deck-workflow.md`).

## Contents

- Files
- Title page
- Links, backups, and Back buttons
- Handout and accessibility
- How Beamer reacts to an edit

## Files

```
talk/
├── conference.tex      one file per venue still in use
├── script.tex          speaker script
├── results.tex         values and phrases shared by all decks and the script
├── structure-plan.md   decisions, claims, names, checks
├── cut-frames.tex      frames taken out; never \input
└── figures-slides/     slide versions and crops
```

- **One source for what several decks share** (values, figures, repeated slides), because
  copies drift apart. One master deck or one file per venue: follow the project.
- **One place for each repeated value or headline.** Start from
  `templates/results.tex`; an existing project keeps its own values file. Name the
  source table beside each group, and remove unused macros before delivery.
- **Cuts.** Each block in `cut-frames.tex` has a comment with date, label, and reason.
  Commenting out is fine if the author prefers it.
- **Copies** go to `old/<date>/` (`existing-deck-workflow.md` §3. Reference version, hand
  edits and copies). `build/` and `old/` stay out of version control.

## Title page

- The title under which the talk is announced, normally the paper's, with authors, venue,
  and date. Invent no subtitle; no finding or caveat. A long title breaks into two balanced
  lines. Read the page as the organizer and as a stranger would: who, where, which session,
  which day? Leave off what the files do not say, and ask for it in your message.
- Each author with the right institution: `\AuthorAffil{Name}{Institution}` in
  `\author{...}`, with `\institute{}` empty. One shared line only if it holds for
  everyone. Up to three authors go in one row (code in `templates/results.tex`),
  four in a 2-by-2 grid: `A & B \\[1.6em] C & D` in a `{@{}cc@{}}` tabular.
- Disclaimer: quiet, at the bottom, in the exact wording that the institution, the paper, or
  an earlier deck gives. If it is long, use two or three small lines or a slide of its own,
  never a shorter version. The rest of a manuscript's first footnote (thanks, status of the
  draft) is written for its readers: take over only what this room must know, and every
  notice that an employer, funder, or data provider requires in talks.
- `[plain]` and not counted: `\addtocounter{framenumber}{-1}`. Roadmap, dividers, and the
  index of backups carry no number either (`[plain,noframenumbering]`), so that the total
  tells the room how much talk is left and the first backup is A1. In a deck the author has
  used, only propose this: a script or notes may cite the numbers.

## Links, backups, and Back buttons

`\AppendixStart` opens the appendix in a bundled theme: numbering switches to A1, A2,
and the main total stops. A backup is reached from the slide where its question comes
up, and one Back button returns to the exact view the speaker left:

```latex
% main slide with three views
\hypertarget<3>{main:robust}{}%
\only<3>{\PlaceNav{\hyperlink{app:robust}{\beamergotobutton{Robustness}}}}
% backup
\hypertarget{app:robust}{}%
\BackButton{main:robust}
```

- A deck with its own theme has no `\PlaceNav`, `\BackButton`, or `\AppendixStart`. Use
  its own buttons, or plain Beamer at the end of the last line, so that nothing moves:
  `\hyperlink{app:robust}{\beamergotobutton{Robustness}}` and
  `\hyperlink{main:robust}{\beamerreturnbutton{Back}}`. For a total without backups,
  load `appendixnumberbeamer`.
- Without `<3>` in `\hypertarget`, Back lands on the first view and the speaker clicks
  through again. A labeled frame works too: `[label=sample]` gives the targets `sample<1>`,
  `sample<2>`. A frame limited to `<3>` has only `sample<3>`.
- A target such as `main:robust` is safe in `\hypertarget`, but never bare in
  `[label=...]` (§How Beamer reacts to an edit, below).
- One backup, one origin. If two slides need it, give it two labeled return buttons.
  An index of backups needs none: only a backup that no slide opens returns to the index.
  Several buttons on a slide share one `\PlaceNav`.
- New backups are full pages in body type, without builds, in the order of the main
  slides. Report old ones that repeat a main slide or that nothing opens.
- Moving, cutting, or adding a click can break links. XeLaTeX does not report a missing
  target; `check_deck.py` reads the links from the PDF, and it also reports a backup
  whose return button leads to another slide or build. Click each new link.

## Handout and accessibility

- `compile_deck.py --handout` writes a separate handout PDF, one page per frame, and
  leaves the source alone. Tag every swap, or both versions are printed one after the
  other: `\only<1|handout:0>{A}\only<2|handout:1>{B}`. Look at the handout before you share
  it.
- The delivered PDF is one self-contained file that opens without a network.
- Beamer cannot make a tagged PDF. If an institution requires one, say so early and
  point to its accessibility office.

## How Beamer reacts to an edit

A frame is one vertical box, not a canvas. A word that wraps adds a line, shrinks
every stretchable gap, and moves what is below it.

- `\vfill` means "take all the space that is left". Use it to anchor one object, not
  to separate ordinary items.
- `height=.6\textheight` is a share of the whole text area, not of what remains
  under a two-line title. Lists already add space, so extra skips double it.
- To open or tighten one slide, use local `\itemsep`, `\medskip`, or `\vspace`, not new list
  defaults.
- A colon in a frame label (`[label=main:x]`; write `[label={main:x}]`), a macro with `#1`
  defined inside a frame, and `\medskip` inside a paragraph go wrong. The scripts report all
  three, the last only when it starts a line of the source.
