# Discussant decks

A discussion helps the room judge the paper and helps the authors improve it. The room comes
first: "A discussion is not a referee report spoken out loud" (Pedersen, quoted by
[Choi](https://sangmino.github.io/Documents/r41.pdf)). Other sources: the Dallas Fed's
["Tips on Being a Good
Discussant"](https://www.dallasfed.org/~/media/documents/educate/events/esp/tipsdiscussant.pdf)
and ASHEcon's ["How to Be a Good
Discussant"](https://ashecon.org/activities/news/how-to-be-a-good-discussant).

## Contents

- Before you write
- Size
- The slides
- A comment slide
- Wording
- What you say
- Numbers

## Before you write

- Assume that this is the version to be presented, and name its date. Marked confidential?
  Ask before reading on: it goes to your model provider.
- Read once for the impression, then for answers to your questions. Check the key
  table or equation yourself.
- **Search the whole paper, appendix included, for each test you want to
  suggest.** Note where it is, or "not found", in a source comment. If the
  authors did it, credit them and say exactly what is still open.
- Start from the discussant's own notes. Keep at most three comments, the one that would
  change the main result most first: time may run out. For each, finish this sentence: "if
  this is right, the room should take away something different, because ...". Without an
  ending it is a detail for the authors.

Useful kinds: a back-of-the-envelope check, a simpler intuition, another reading of the
result, a confounder that could overturn it, a wider implication. Your own work only if the
comment needs it.

## Size

The organizer's number is your speaking time (`check_script.py
--speaking-minutes`). Only if you own the whole session, questions included,
use `--slot-minutes --genre discussant`, which caps speech at 80%.

| Speaking time | Slides | Comments | Words, about |
|---|---|---|---|
| 5–7 min (common at ASHEcon) | 4 | 2 | 600–850 |
| 10 min (Dallas Fed's limit) | 6 | 3 | 1,200 |
| 12–15 min (Choi gives 10–15 as typical) | 6–7 | 3 | 1,450–1,800 |

In a short slot, keep what the strongest comment needs and drop the weakest comment.
End a little early.

## The slides

1. **Title.** The paper's title, its authors, then "Discussion by" with your
   name, affiliation and any disclaimer your employer requires.
2. **The paper in one slide.** Question, design or model, findings, one line
   each, told in the authors' favor, and a last line with its contribution.
   Under a minute aloud, a little more if the talk lost the room.
3. **Setup,** optional and often the most useful slide. Teach the one thing your first
   comment needs and the talk took for granted: an identity, a timeline, what two
   explanations predict. End on the question that the comment takes up.
4. **Comments,** one slide each.
5. **Summary.** It stays on screen while the authors answer, so it lists what you asked: the
   comment titles, each with its suggestion in a few words. Before them two or three
   specific good things, after them the paper's larger message.

Praise is most believable beside the thing it is about: the contribution line, the
design, the summary. Minor points, typos and citations go to the authors on a separate page.

## A comment slide

- Title: "Comment 2: Could sorting explain the late rise?" The question or short
  request says what the comment is; the number, a default, says where you are.
  Never the number alone.
- Body: what the paper finds or assumes, your concern, and as the last line
  **Suggestion:** with one or two actions and the question they would answer, so that the
  room hears problem and remedy together. Bullets, a figure, or a short calculation can
  carry the concern.
- One concern per slide. Everything you leave out becomes a prepared answer.
- For a point about a mechanism, use **one tiny example** the room can compute in
  its head: two or three people or firms, round numbers, words instead of symbols,
  and one thing that changes. Say that it is an example. A realistic version is
  for questions.
- Static slides are fine. If they unfold, use `\uncover`, so that nothing moves.

## Wording

Be kind: "Think about how you would like to receive feedback and be 10%
kinder" (ASHEcon). Say what you expected and why, then ask. Do not discuss the
paper you would have written.

| Instead of | Say |
|---|---|
| The paper cannot tell sorting from training. | Is there a way to see who was hired before the course began? |
| The sample is too special. | How different would this look in a small town? |
| The authors must add a placebo. | A placebo in the years before the reform would settle this for me. |

(Invented examples.)

## What you say

- **Opening,** 20–45 words: thanks, one honest line of praise, start. The
  title, the authors and the topic are already known.
- **Each comment** says what you ask, why the answer matters for the main claim, what
  makes you ask (a fact or the example), and what the authors could do. Add what each
  possible answer would teach, and an easier version if the data may not exist. The
  order may change.
- **Close,** about 60 words: what the paper contributes, its larger message, thanks. Do not
  read the list.
- **Answers.** After the script, write short replies to what the authors may say: that it is
  in the appendix, or that the data do not exist.

Write these in the discussant's own words; `templates/discussion-script.tex` has the
order, not the phrases. `speaker-script.md` covers cues, pace and clicks.

## Numbers

Keep one unit in slides and speech ("two percent", not "0.020"). Before you build on a
number of the paper, redo its arithmetic with the units: a level is not a growth rate,
and a percent is not a percentage point. Give every number from the paper its table and page
in a source comment. Label your own arithmetic, or your own line on the authors' figure, on
the slide ("my calculation: 3% x 0.2 = 0.6%", invented), so that nobody takes it for the
paper's.
