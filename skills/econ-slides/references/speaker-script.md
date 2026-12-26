# Speaker scripts

For a discussion, use the spoken part of `discussant.md`; the sections on timing, cues and sync
here still apply.

## Contents

- Start from the speaker's words
- One block per slide
- Speaking style
- Opening, answer slide and conclusion
- Delivery cues
- Time and cuts
- Sync with the deck
- Q&A
- Rehearsal loop
- Revising a script the speaker already uses

## Start from the speaker's words

Under pressure people recall what they have said before; a sentence by somebody else has
to be learned first.

1. Settle the slides first, except the opening (below).
2. Look for earlier scripts, transcripts, recordings and notes. Transcribe on the user's
   machine; ask before sending audio anywhere.
3. Draft each block from these sources, in this order: what the speaker said; their earlier
   scripts; the paper's wording; new prose. Take their sentences and change what the deck has
   outdated. A script that somebody else wrote for them is new prose. `check_script.py script.tex
   --own transcript.txt` counts the sentences that are theirs and lists the others: each of those
   needs a reason. Begin with the opening, the examples and the lines to learn by heart: those
   must be theirs. Say "I" or "we" as the speaker does.
4. Remove fillers and slips. `check_script.py script.tex --was OLD.tex` lists what is
   reworded or gone, and new lines to learn: put back what no new slide, number or note changes,
   and tell the speaker the rest. A recording is a source of wording, not of facts: the slide
   and the paper decide on numbers and units, and on who, where and how many ("in each region" is
   not "from each region").
5. **The speaker's notes are decisions,** a coauthor's are proposals. Give each a row `note` in
   the plan: the thought behind it and every place it touches. A refused thought stays out in
   other words too, and "slow" may ask for fewer points.
6. If nothing exists, write the full draft in plain spoken words of the talk's language, and
   offer to adapt it to two slides that the speaker says in their own words.
7. If the speaker works from short notes, correct them in place, in their form.

## One block per slide

Start from `templates/script.tex` (`theory-script.tex`, `discussion-script.tex`), or
keep the format of the speaker's earlier script. Key each block to the exact frame
title. The usual order is:

1. **Link.** One sentence: what we just learned and what this slide adds, or
   the question it answers. Say so when the talk changes part.
2. **Message.** The point of the slide, in the slide's own key words.
3. **Exhibit.** What it measures, axes and units, where to look, then the
   lines or cells that matter, one at a time. "Same axes as before" is enough
   for a repeated layout. If it helps, say what one would expect, then reveal.
4. **Reason.** Who does what, or what in the data or the formula produces the result: one
   short chain of things the talk has shown. If the paper gives no reason, ask the author.
5. **Consequence.** What it means for the question. The next link follows.

```latex
\scriptframe{Hiring rises after broadband arrives}{1.5 min}{%
  So firms did connect. Did it change what they do? It did: hiring rises,
  and it keeps rising. This figure shows employment relative to the year
  before the line arrives. \Memo{Look at year three: firms are about a
  tenth larger.} \Click{1} Now split the firms by how they used to recruit.
  The rise is larger where jobs were filled through a notice in the window.
  That fits a simple idea: online, the notice reaches people who never pass
  the door.
  \Watch{Point at zero first. Pause before year three. Percent, not points.}
}
```

(Invented example.) A simple slide can skip steps. Before you show a block, read it after
the previous one, with its slide open: does it follow, does it say what the slide shows, has
the listener met every term, is each phrase the speaker approved still there? A wish about
one block, such as a linking sentence, holds for all blocks you have not shown yet. Also:

- Use the slide's nouns, not its sentences. Follow the order of the bullets and add what
  they leave out.
- Every number and finding that is spoken is on the slide or announced ("in the paper"),
  because listeners look for it. For a line the speaker will neither say nor point at,
  propose a cut; sources, units and formal conditions stay.
- After a click, name the thing again instead of "this". Say what a mark, a sign or a
  share stands for before you use it.
- *Equation:* say what each symbol means as it comes up, first the one on the left, not the
  algebra.
- *Data:* source, unit, period, sample, outcome, treatment, unusual measures, in ordinary
  words.
- *Model or proposition:* who decides what, when and knowing what; the result in words; the
  force behind it. A formal statement is read as it stands, or in silence, then explained.
  Before you name an abstract effect, compare two concrete cases that differ in one thing.

## Speaking style

- **Few numbers.** Say a number only if the sentence is empty without it (the headline, both
  sides of a comparison, the values that define an experiment), with the unit and
  rounding on the slide. Turn the rest into words: "about half", "it jumps, then levels
  off". Read a coefficient as a change the room can picture (treated or not, a typical
  difference in x) and what y does.
- **Talk to the room.** "I", "you", "let me", "look here". "This figure shows"
  is fine if the sentence goes on to say what is measured or where to look.
- **Plain statements,** with the verb that `source-integrity.md` allows and the limit once:
  a hedge in every sentence tells the room that the authors doubt the result.
- **Sell with the result, not with adjectives.** "First", "new" and "surprising" ask
  listeners to take your word; the size and what it changes let them judge.
- **One running example** with round numbers can carry the puzzle, the
  mechanism and the result. Say that it is an example, and drop it where the
  setting differs.
- **Sentences this speaker can say:** about 15 words on average, none over 35; words they
  already use, no idioms, and another word for one they find hard to pronounce.
- **No stock phrases** that nobody says aloud: a room hears them as a text being read.
  `check_script.py` lists the common ones, such as "delve" and "it is worth noting".
  Keep any word the speaker really uses.

## Opening, answer slide and conclusion

**Title slide:** under half a minute, while the room settles: thanks, coauthors, a
disclaimer if one is required.

**Up to the main answer:** write slide text and speech together, with the same first point
on both: the room understands all the rest through these slides. Offer the opening in a form
that the speaker can try aloud as a whole. Test it on someone who does not know the paper;
then change it only for a reason.

**Conclusion:** the slide lists the points, so do not go through them. Return
to the questions asked earlier and say what the answers mean, with at most the headline number. No
new claim. End on the implication that the slide gives; a short "thank you" after it is fine. If
the speaker's script goes through the points, propose this version.

## Delivery cues

Put each cue beside the words it belongs to.

- A **Before you start** box: time marks, hard words, habits to watch.
- `\Watch{...}`, one line of at most about 30 words per slide: where to point,
  where to pause, a hard word, a number or unit that is easy to get wrong.
- `\Memo{...}` marks the one or two sentences to learn by heart.
- `\Optional{...}` marks a passage that can be skipped when time is short, never the
  only one that covers a line on the slide.
- `\scriptopening` holds the words over the title page, `\BeforeYouStart` the box, and
  `\ScriptAppendix` with `\Question` the Q&A.

These macros are in `themes/econ-slides-script.sty`. `\Watch` and the box do not count as
speech; `\Memo` and `\Optional` do.

## Time and cuts

- `talk-structures.md` owns the shares of a session. The default pace is 135 words a minute,
  pauses included. It is a guess: ask how long one run or block took, and pass `--wpm`. Until then,
  fill at most about 90% of a speaking time.
- Put a time mark where the speaker can still act on it (the end of the opening, before and
  after the main result) and say what to skip if late.
- Minutes at the board, and pauses to read a formula, are not in the word count: take them
  off the clock first.
- Never pad. For a small overrun cut repeated points, narration of what is
  visible, side results. Keep links, examples and reasons: they carry the listener. For a large
  one move whole slides (`talk-structures.md` §Changing the length).

## Sync with the deck

- Every main slide has a block with exactly its title, in deck order. Refer to
  slides by title or label; numbers move.
- `\Click{k}` marks the k-th key press on that slide, so a slide with three
  builds has `\Click{1}` and `\Click{2}`. Mark builds that change the evidence
  or the argument. Bullets that appear one by one need no mark if the text
  follows their order.
- `check_script.py` (`--help`) has `--frames 4..9` for a script that covers one section,
  `--qa-sheet FILE` for slide numbers quoted in another file, `--ignore-macro NAME` (also in
  `round.py`) for your own note macro, `--waive NAME` for one kind of finding, and `--deck-pdf
  FILE` when the PDF is elsewhere. For a number "no slide shows", look at the page first.

## Q&A

Group likely questions by theme. For each: the question in bold, an answer of 30–90
words, and the backup to open, by title. The first sentence answers (yes, no, or the
number), also when the answer is no; then say what still holds. Mark questions people
have already asked. This part is outside the speaking time. After the last change, read each answer
against the new script and slides.

## Rehearsal loop

Offer this after the first full script:

1. The speaker records one or two runs; transcribe them locally.
2. Compare pace, minutes per slide, misread numbers, and unclear words with the script, and
   work only on those places. Good spoken sentences move into it.
3. Listeners' questions become a script line or a Q&A answer.

## Revising a script the speaker already uses

- They may know it by heart. Change only what new slides or numbers force: a merged slide takes
  whole sentences from both blocks, in the order of the new slide from the top, and what moves to
  a backup takes its sentences along. Show old beside new (`--was`).
- Compare the new PDF with the last one the speaker approved (`compare_decks.py OLD.pdf
  NEW.pdf --packet changes.pdf`).
- A sentence the speaker wrote is theirs: send suggestions as a list. If it is
  inaccurate, offer a simpler true one. A changed slide changes its block, but a sentence
  the speaker prefers does not change the slide.
- For a new venue, rewrite the opening and keep the example and the explanation of the
  mechanism. A broader room needs new explanations, not a longer script.
