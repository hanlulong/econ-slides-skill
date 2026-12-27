# Working on a deck that already exists

Use this file whenever a deck for this paper exists. The author's deck sets the design, the
wording and the order. Do not load a bundled theme, replace the preamble, change the engine or
impose a standard arc unless the user asks for a new design; settled wording and exhibits stay
even then.

## Contents

1. Small edits: one or two slides
2. What you may change without asking
3. Reference version, hand edits and copies
4. Match the deck's style
5. Procedures: new talk from an earlier one, same slides, new results, added
   slides and backups, polish, new length
6. Revision rounds
7. Near the talk
8. Verify and report

## 1. Small edits: one or two slides

1. Read the live file again (sync or pull first if it is shared or edited on
   the web). "Slide 6" means the number printed on the slide, not the PDF
   page; `compare_decks.py --map talk.pdf` lists number, page and title.
2. Keep the old source, PDF and `.nav` file (it tells main slides from backups) in a
   temporary folder; a small edit needs no dated copy in the author's project. If the PDF is
   missing or older than the source, compile the untouched source first and keep that PDF.
3. Make the requested change and nothing else. One exception: a number you were asked to
   correct is corrected wherever the same quantity stands (summary, conclusion, script),
   because the room notices two versions of one fact. The source comment tells whether it is
   the same quantity; equal digits do not. If a name changes, list the other places and ask.
   A shorter wording must still make the same claim: same scope, strength, and direction, in
   the author's own terms ("How much do smaller classes raise test scores?" is not "Do they
   raise test scores?"). If you would have to warn about your wording, use a better one.
4. Run `compile_deck.py talk.tex`; it uses the deck's own engine. Look at the slide, all its
   builds, and the slides before and after it. If a PDF sits beside the source, replace it.
5. After the last change, run `compare_decks.py OLD.pdf NEW.pdf --slides 6`, naming every
   slide that had to change: no other may differ. For a changed number, check it against its
   source. Then delete `build/` if you created it.
6. Report in a few lines: slide, old text, new text, what you checked. If the same
   wording stands elsewhere, or another slide has a fault, say where and leave it.

Stop here unless the edit touches an exhibit, a main finding, an assumption, the sample, a
definition, the order, a shared macro, or more than two slides.

## 2. What you may change without asking

This table is for slides the author wrote, edited, approved or presented. On your own draft,
or one they call unreviewed or put together by somebody else, apply and report. "My draft"
is theirs; if you cannot tell, treat it as theirs and ask. Inside an unreviewed draft the
table still holds for slides from an accepted talk, hand edits, and what the author's notes
decide.

| Do it and report | Ask first, showing old and new |
|---|---|
| Exactly what the user asked for | Any other title, wording, takeaway or caveat |
| Numbers, table cells and figure files, when no sign, ranking or named exception changes | Equations, symbols, definitions, names of objects |
| Date, venue, typos, compile faults, dead links, anything cut off or printed over something else | Order, builds, added, merged or cut slides |
| What an approved change breaks: links, the same number elsewhere | Layout, spacing, colors, type size, macros, preamble |

- **No surprises.** If the speaker reached this slide without your note, would anything
  new, moved or missing make them stop? Then show it first.
- The verb sets the mandate. "Check": report and change nothing. "Update": new numbers
  and what they force. "Improve", "polish", "make consistent": repair accidents in the
  live file; make better titles, wording, and order as finished pages in a copy
  (`talk-proposed.tex`, deleted once decided) and show them as numbered proposals with a
  before/after packet (section 8), so that a yes only has to install them. Leave out what
  is mere taste.
- "Why is this slide here?" wants an answer, "Could you shorten this?" the change. If it
  can be both, answer, show the change, and keep it out of the live file.
- When the author makes a comment a rule, write it with its reason into
  `talk-preferences.md` and quote the line back.
- The mode decides how the right column is handled: *propose* (the default: show
  and wait) or *apply* (go ahead and report); "approve all" in an older file means to ask
  before every change. The author's latest word on it wins.
- **A line that was wrong before you came,** also against the old paper, stays until the author
  decides (one that the new paper makes false: `SKILL.md`, step 5), but it is the first point of
  your message. Outside small edits, put the corrected sentence under it in the source as
  `% PROPOSED: ...`. On a slide you have to rebuild or merge anyway, write the correct line and list
  it. Build that slide from the author's own lines, formulas and symbols; a shorter formula is a
  proposal.

## 3. Reference version, hand edits and copies

**Reference.** Before the first edit, name the version everything will be compared with: the
last one the author wrote, approved or presented, never your own earlier revision or a draft
they have not reviewed. For such a draft the reference is, slide by slide, the accepted
slide with the same job: a speaker can defend what they have told a room. Where there is
none, the paper and the guides decide.

**Baseline.** Find the root file, its `\input` files, venue cuts, and the code
that writes figures, tables or number macros (edit the generator, not its
output). Build the untouched reference with the project's own engine and
instructions (`% !TEX`, `latexmkrc`), look at every page, and keep that PDF,
its `.nav` and `.log`, and the checker's JSON (section 8). A PDF older than its
source is not a baseline. If no build is possible, ask before changing layout.
If the final deck is built elsewhere, for example on Overleaf, compare one PDF
from there with yours. If your build does not look like the PDF that was
presented and a bundled theme is not beside the deck, the theme has changed since:
put its old file beside the deck.

**Hand edits.** Before each round, compare the live file with the last version
you wrote. What a person changed in between is a decision: keep it, say that
you saw it, and ask if it looks wrong. If the file moved while you worked,
stop and redo the edit on the new text. One writer per file at a time.

**Copies.** One file at a time is the current one for a talk; name it, because edits in
two files get lost. Before a round that cuts or rewrites slides, save source, PDF,
`.nav`, script and figures as found in `old/<date>/` (or as a clean git commit; outside
the folder if it is synced or shared). Move a cut slide unchanged to
`cut-frames.tex`, which the deck does not input, with its old position, the
date and the reason. If the author parks slides as comments, leave them where
they are. "Go back" means the saved text, character for character, not a
rewrite from memory.

## 4. Match the deck's style

Weigh the evidence in this order, an unreviewed draft last: the deck's rendered pages;
conventions repeated in its source; a recent deck by the same author for a similar room;
older or coauthors' decks. Do not average two styles. Before adding or restyling a slide,
note in a few lines:

- class options, aspect ratio, theme, fonts, margins, footer and numbering;
- title page: which author has which institution, and the disclaimer's wording;
- frame titles: finding or object, case, alignment, use of `\framesubtitle`;
- body, table and note sizes; bullet glyph and depth; `[t]` or centred; gaps;
- what each color means, and how the deck stresses a phrase;
- exhibits: width, notes, how the reading line is set, rebuilt or imported;
- builds: the commands used and what happens to earlier content;
- buttons, Back targets, appendix numbering; macros and label names.

Then copy the closest existing slide and replace its content, label and source comments, using
the deck's own macros, colors and spacing. A paper figure that you redraw gets the colors, fonts
and names that this deck gives the same objects. Keep list, table and font settings inside the
frame. Keep the author's devices even where `slide-rules.md` prefers another: in one slide with a
different manner the room looks for a meaning. Change a shared macro only when every use should
change, and then look at every page. `style-guide.md` §How Beamer reacts to an edit explains why
one added word can move everything below it.

## 5. Procedures

### New talk from earlier talks, or a draft put together from them

1. Collect the decks, scripts and recordings for this paper, by the author and by
   coauthors, and open them page by page. The accepted one is usually the last
   presented; if unclear, ask.
2. Copy that deck to the new file. The first draft you show is this deck with its title
   page, numbers and exhibits updated and the requested changes made. If you were given an
   unreviewed draft, work in its file. A copy has no PDF of its own beside it, so pass
   `compile_deck.py` the engine it reports for the original (`--engine pdflatex`).
3. In the slide table of `structure-plan.md`, note for each slide where it comes from
   and what happened to it: kept, numbers updated, edited, merged, moved to backup,
   cut, or new. The last five need a reason from the request, the clock or the paper.
   Before you draw a new slide or layout, look for an accepted one with the same job,
   in this deck, a coauthor's, or the author's other talks, and start from it.
4. **Then go the other way,** because a draft does not show what it lost. Run `round.py talk.tex
   --plan structure-plan.md --accepted SHORT.pdf LONG.pdf --style-of OWN.pdf`, first on the draft
   as it came. What every accepted talk kept in its main part, the short one too, is what a room
   needs: it comes back in its accepted form, with current numbers, also if another slide says it
   in words. The minutes come from slides that no accepted talk has: of these keep the new
   results that carry the claim. With only one accepted talk see `talk-structures.md` §Changing
   the length.
5. **Lay it out as the speaker does.** If their own last talk is plain, so are new slides and an
   unreviewed draft: bullets in one column, nothing beside the exhibit. Accepted slides stay.
6. **Fill in "Why each part is there" in the plan** from the paper: what is studied, why each
   part is needed, what an estimate means in words, the closing points. The words go on new and
   unreviewed slides; for an accepted one, quote its own line or propose one. What an earlier
   talk said for the theme of its own event stays behind.
7. Carry titles, definitions, quotations and key sentences over word for word, also where a
   draft for a similar room rewords them: the speaker knows them, and coauthors have agreed
   to them. Change one only for a fault you can name; a term this room does not know is one.
   The older talk says how to put it, the newest paper what is true: a claim or number that
   the paper lacks or contradicts is corrected or asked about.

**A draft for another kind of room,** such as the public, keeps its own titles, stories and
examples if they are true: steps 4 and 7 are for a similar room. What they would bring back, you
only propose.

### The same slides

When the user says "use the same slides", copy the frames with the macros, figures, builds and
link targets they need. Compare the source blocks with the originals and report "n of n frames
identical" plus each edit that compiling required. Report stale numbers; do not change them
silently, and do not improve anything.

### New results or a replaced exhibit

1. List each figure, number, assumption, sample and definition the update touches: old,
   new, and the run or paper version it comes from.
2. Mark every change in sign, ranking, largest item, named exception, number
   of groups, or unit.
3. Find every title, bullet, label, conclusion and script line that the new values make
   false. On each slide with a changed exhibit, go through **every** sentence, the ones you
   did not touch too, clause by clause, and mark it true or false against the rows it names.
   What gets missed is an exception, a rank, or a word such as "only", "most" or "twice".
   Where an assumption, sample or definition changed, ask of each result that rests on it:
   does it still hold, for whom, and does it say more than the assumption? A line that only
   repeats it is no result: propose to cut it.
   The answer slide, the conclusion and the backups state the result without the exhibit:
   record each old number, name or largest item as `replaced` in the plan, and `round.py`
   shows where it still stands. A false count or list of names gets the new one, not a
   vaguer word: the listener counts the bars. If the method changed, search the whole deck
   for each mention of it.
4. If steps 2 and 3 find nothing, update and report. If they do, finish the update in the copy
   (section 2) and leave the live deck on the old results; if nobody can answer, finish it in
   the deck and save the old one. Open your message with the list, the cause (change one input
   at a time), one sentence of economics the speaker could say aloud, because the room asks
   why a number moved, and the choice of staying with the old results. Test a cause before
   you name it: where that input is switched off, the result must not move. If none passes,
   say so: the author decides which result stands. Call a cause "likely" if only the new
   paper gives it. Rewrite only what became false, in its place, and move bold and color with the
   story. If the new evidence is weaker, reduce the title to what still holds and say what
   was lost.
5. Use one generation of results in figures, numbers, text, backups and script. If the
   author stays on older ones, tell them which numbers differ from the paper.
6. Put the new number inside the author's sentence, with its rounding and unit: the room
   should hear a finding, not a run of the code. Write "Doubling the subsidy raises
   take-up by about 12 points", not "Case S2: take-up +12.3 pp" (invented numbers).

### Add slides or backups

1. Place a slide where it answers a question already raised or supplies what
   the next result needs. A new slide does not need a new section.
2. Use only the symbols, names and running example already in the deck. If the
   request cannot be written with them, say so in one sentence with two
   options before drafting.
3. A backup is opened in the middle of a question. So it answers one question you can
   name (`% Backup answers: ...`), shows everything at once, and defines its own terms.
4. Put its button on the slide where the question arises, and one Back button
   to that slide (`style-guide.md` §Links, backups, and Back buttons). Follow
   the deck's numbering and order, and do not call `\appendix` twice. If the
   deck has no buttons, do not start a system for one backup.
5. "Discussion" can mean the authors' interpretation or a discussant's
   comments. Ask if unclear; for the second, follow `discussant.md` in this
   deck's style.

### Polish selected slides

Render the slides and their neighbors first. Repair what looks like an accident
(cropped, off center, uneven, the wrong color for its object); propose, in the copy, what
looks like a choice (titles, wording, order, cuts).

### New length or venue

For the same length, change the title page (use the day of the talk) and list
other ideas. For a shorter, longer or different kind of talk, follow
`talk-structures.md` §Changing the length, under the permissions above.

## 6. Revision rounds

**Propose so that a short answer is enough.** Decisions that do not depend on each other go
into one numbered list of at most twelve ("all but 3 and 7"). Claims, titles, headline
numbers, cuts and order stand alone, at most three in a message. Each has the cause, old and
new with the changed words marked, and a recommendation. Name every phrase that goes, and
never call a new argument a fix. Show rendered pages at the same scale when the change is
visual. With invented numbers:

```text
Slide 7, "Rents rise more in tight cities" (PDF p. 12)
Why:  the new sample moves the share from 31 to 28 percent
Now:  Tight cities account for almost a third of the rise
New:  Tight cities account for **more than a quarter** of the rise
I suggest the new line; the old one now disagrees with the chart.
```

**Show options as real slides**, one after the other in one PDF with the same slide
number and a tag that the author can answer with, for example "2A" and "2B". Remove the
tag and the losing frame once the choice is made.

```latex
\begin{frame}{\colorbox{yellow}{2A} Title} ... \end{frame}
\begin{frame}[noframenumbering]{\colorbox{yellow}{2B} Title} ... \end{frame}
```

**After a rejection,** change one thing in the author's text, not in yours: the point or the
order may be wrong, not the words. After a second one, restore it and ask what the passage
should do and which words bother them; do not write a third fresh version.

**Record decisions** at the top of `structure-plan.md` (start from
`templates/structure-plan.md`): the exact words to keep, avoid or replace, where, and
the reason. `round.py --plan structure-plan.md` finds them in slides and script, and
`round.py --find "words"` lists every place of a phrase. If a new version drops one of
the author's phrases, say so.

**Comments from a practice talk, coauthors, or reviewers are proposals too.** Sort them:
first what is false, then what several people did not follow, last what one person would do
differently. Name the slide, say whether the cause lies in the slide, the script or the
paper, and add the finished change; settle the slide before the words
over it. A caveat the author declined stays out if the claim is
true without it; if it is not, propose a weaker claim, once, with the evidence.

**Update the script in the same round** if the user is working on both; otherwise list
the blocks that are now out of date.

## 7. Near the talk

A practice talk is there to produce changes. But once the slides have been sent, or too
little time is left to rehearse a changed version, the version the speaker knows stays live.
Ask if you are unsure; in the last days before the talk, assume it. Fix typos, compile
faults and whatever the author asks for, in the live file. New results, notation or
structure that the author did not ask for there go into a separate candidate file with a
one-page list of what changes on each slide. The candidate replaces the live deck only after
the speaker has walked through it and said yes. Your own rounds now look for errors only.

## 8. Verify and report

`round.py talk.tex --before old/2026-05-04/talk.pdf` does all this in one command;
`--engine`, `--slides`, `--allow`, `--packet` are passed on; `--build-dir` keeps its files out
of a synced or shared folder. With an unreviewed draft as `--before`, leave out `--slides` and
`--allow`, so no change is outside the request, and add `--full`. The reading sheet holds what
the changes touch, and every sentence a new number or exhibit may have made false; on slides
you were not asked to change, propose the correction, or make it if nobody can answer.
`--full` puts every main slide on it. Keep the `.nav` and `.log` beside the earlier PDF. By
hand, `check_deck.py --baseline-json` compares with the saved `--json` result of the
reference; only new blockers fail. `--all` prints every finding, `--waive NAME` hides one for
one run; waive in the source only when the author asks. Then compare slides:

```bash
python3 <skill-dir>/scripts/compare_decks.py old/2026-05-04/talk.pdf \
  build/talk.pdf --slides 8,17-22,A14 --packet build/changes.pdf
```

`--slides` takes the slides you were asked to change, by the number printed in the reference;
`--allow numbers` accepts one kind of change everywhere. For a shorter version use `--allow
removed,backup,navigation`, for slides you were asked to add `--allow added`. Exit 1 lists every
other change: restore or propose it, never widen the options to silence it. Read the notes too:
"open both" means that a figure file differs but looks the same. Then look at each changed slide
with all its builds and neighbors, and at every page after a change to a shared macro, font or
theme, or before delivery. If the request named particular slides, report faults on the others
and do not fix them.

The report (`SKILL.md`, step 6) also says that the other slides are unchanged, where the live
files and the saved copies are, and for each new result, in plain words: what is compared, what
is held fixed, the number with its unit, and why it goes that way.
