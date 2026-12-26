# Talk structures: clock, audience, story, path

This file owns the length of a talk, its audience, its story and the order of
its parts. Slide counts are for content slides; title, dividers and appendix
are extra.

## Contents

- Clock and slide budget
- Audience
- The story: settle the headline claims first
- The default path of an author talk
- Paths by type of paper
- Formats
- Changing the length

## Clock and slide budget

First settle what the number means. A **total session** includes questions. A
**speaking time** does not: the discussant and the question period sit outside
it. If the request does not say, take a conference, seminar or job talk as a total
session and a discussion or a slot under 10 minutes as speaking time, and list that as
an assumption. The two need different checks (`check_script.py --slot-minutes` with
`--genre conference`, `seminar`, `job-talk` or `discussant`, or `--speaking-minutes`).

- **Conference:** prepare speech for 75–80% of a total session.
- **Seminar or job talk:** 60–70%. Piazzesi: "For a 1 ½ hour presentation, plan to talk for
  1 hour and prepare 30 slides." In a [study of 2019 economics
  seminars](https://conference.nber.org/conf_papers/f170736.pdf) (Dupas and coauthors),
  questions took about a third of a 90-minute slot.

| Total session | Kind of talk | Planned speech | Content slides |
|---|---|---|---|
| 5–10 min (usually speaking time) | lightning | 4–8 min | 4–7 |
| 15 min | conference | 11–12 min | 6–8 |
| 20 min | conference | 15–16 min | 8–10 |
| 30 min | conference | 22.5–24 min | 10–14 |
| 45 min | conference | 34–36 min | 15–20 |
| 60 min | seminar | 36–42 min | 16–22 |
| 75 min | seminar, job talk | 45–52.5 min | 20–28 |
| 90 min | seminar, job talk | 54–63 min | 24–32 |

These are starting points, not quotas. Count 1.5–2 minutes per content slide, more for the
main exhibit or a proposition, and add the minutes at the board. Never plan one slide per
minute in a full talk (Cochrane). A 60–90 minute slot with questions only at the end keeps
the conference share. Ending a few minutes early is fine; running over is not. The
organizer's own limit on time or slides wins.

## Audience

Choose the row at intake, write it in the structure plan, and let it decide
what the slides carry.

| Room | Open with | Equations and terms | Exhibits | Close with |
|---|---|---|---|---|
| Field experts | the result and what they believed before | keep the key equation and the mechanism; skip the obvious | real estimates with units and uncertainty | findings and what they change |
| Economists from other fields (most seminars, job talks) | the question in plain words, then the answer | the equations the main result needs, each symbol said in words; theory and structural talks follow their own path below | one main exhibit per result, measure defined | findings and why they matter outside the field |
| Policy officials | the question and its answer, then the reason: they decide with the first and need the second to trust it | none; the mechanism as one chain in words | few bars or lines | what the results mean for the decision |
| General public | the story in one sentence | none; the mechanism as a picture or everyday example; acronyms spelled out | one chart per slide; measure and unit in the subtitle | one message or one question |

- Choose the row by what the room will do with the result, not by its employer: a
  research seminar at a central bank is a room of economists. If economists and officials
  sit together, keep the technical part in one block that can be skipped.
- Label a recommendation the analysis did not test. Some speakers may not give advice: ask,
  then say what the results imply and stop there. Plain language must not strengthen a
  claim. The last two rows are starting points; ask the organizer what the room expects.

## The story: settle the headline claims first

Agree on **one primary takeaway and up to two supporting claims** before writing slides
(`SKILL.md`, step 3); all must pass the headline tests in `slide-rules.md` §Titles and
headlines. Only new evidence, or the author, reopens the choice.

If there are two contributions, say in one sentence how they belong together: a listener
takes home one argument, not a list. If you cannot, lead with the one this room came for.

If your result goes against one the room believes, first state that one as its authors would
(what it assumes, when it holds), then say what differs here.

Ask what a skeptical expert would say first. It is usually about the most unusual choice
(the comparison group, the sample, the measure, an assumption, why a model is needed) or how
this differs from the closest paper. Each answer needs one line on a slide or in the script
where the question arises.

## The default path of an author talk

Merge, split, reorder or drop these roles when the paper is clearer another way. Never
reorder an inherited deck to match the list.

1. **Opening, one or two slides.** One fact, puzzle or policy tension, then the question, as
   the title or on a line of its own in full-size type: who misses it cannot judge what
   follows. By the second slide the room can picture what is studied: the event, policy, or
   decision and who takes part in it; for a method, the task it serves. Name only the papers
   the question depends on.
2. **This paper.** The findings (`slide-rules.md`), then one line on what is new against the
   closest one or two papers, if the opening has not said it: now the room can judge it.
   That takes the place of a literature review. Standard errors and technical conditions
   wait for the evidence; a condition without which the claim is false stays, in words. If
   the opening gave the answer, give its size and reason here.
3. **Roadmap, if the talk has several parts,** so that listeners know where to come back
   in. Three or four plain lines of equal weight, 10–20 seconds. A long seminar may repeat
   it with the other parts in gray.
4. **Setup.** The room needs every object before the first result that uses
   it. *Empirical:* source and linkage, unit and why it is the right one,
   period, N and the restriction that matters, outcome, treatment or exposure,
   nonstandard measures. *Theory:* agents, timing, information, choices and
   constraints, solution concept, the key assumption, in words before
   notation. Data and design may share a slide if nothing becomes shorthand.
5. **Design or mechanism.** *Empirical:* the comparison, what would have happened otherwise,
   level of assignment and inference. *Mechanism:* one force gets a sentence; links that
   reinforce each other get one chain; opposing forces get the same form, and then what
   decides which one wins, before the result that depends on it.
6. **Results.** One exhibit per slide, the exact comparison in words, and a
   reading that gives scale or reason (`exhibit-surgery.md`). With several results, say
   first what they will settle, and keep that order: then listeners know what to look for.
7. **Support.** Robustness is one line or one slide; the rest is backup.
8. **Conclusion.** The answer, then what follows from it (`slide-rules.md`). It is the last
   slide, because it stays on screen during the questions: thank the room aloud, not on a
   slide.
9. **Backups.** One per question you expect (`style-guide.md` §Links, backups,
   and Back buttons). Above about ten, open the appendix with an index of
   buttons by topic.

Previewing the answer is this skill's choice: Shapiro advises it ("Assume the audience is
about to leave"), Cochrane rejects previews.

## Paths by type of paper

**Reduced-form papers.** The setting and what decides who is treated; the
comparison; the diagnostic (`design-checks.md`); the main estimate with its size
against something the room knows; one slide on for whom or why. In a seminar or
job talk, add one main slide on the strongest other explanation and the evidence
against it: that is what the room will ask.

**Econometrics and methods papers.** Where current practice fails, in a familiar
example; the idea in words; the formula; when it fails; one application. Here the
tool is the finding.

**Descriptive and measurement papers.** What could not be seen before; how it
is now measured, with one example of the raw object; why the measure can be
trusted; the main fact with its size; what the fact changes. Validation takes
the place of identification and is never the first cut. No causal verbs.

**Theory.** Get to the model fast: within about 3 minutes of a 20-minute talk, 7 of 45, 10 of 75,
with no literature before it ([Li](https://sangmino.github.io/Documents/r45.pdf)).

- Give a simple example before the general result, taken from the paper or marked for the
  author to confirm: one that a listener with the wrong idea of the result would get wrong.
  Its numbers must add up, because people will check them.
- Proposition: in words, then the formal statement with its conditions, then the intuition.
  The algebra of the proof goes to a backup; in a room of theorists the step that carries
  the idea stays, on a slide or at the board. What is written by hand needs its statement on
  screen beside it. Unproved statements are "informal result" or "conjecture".
- What is new shows only against what the room knows. Start from the familiar case and
  change one thing at a time, until only your mechanism explains the difference.

**Structural and quantitative.** The question, what the model must be able to do, what in
the data pins it down, fit, experiment, what drives the result.

1. One overview slide in words: what the model has in it, why each part is there, and
   what it is matched to, because the room forgives an assumption when it knows its
   purpose. Standard blocks get one line.
2. One slide per equation that a shown result uses. Give no parameter values before the room
   knows what the parameters do.
3. Which feature of the data pins down which key parameter, then fit in one
   exhibit with a word on the moments it misses.
4. The experiment in words, and what it will settle.
5. Results in that order, then what drives them: shut one channel at a time.
   To compare two models: `design-checks.md` §Models and scenarios.

Solution method, parameter tables, functional forms and accuracy checks are
backups unless they are the contribution.

**Mixed papers.** Write down which part establishes the mechanism, which
disciplines or identifies it, and which quantifies or applies it. Order the
talk by that dependency, not by the manuscript, and switch between model and
evidence only when the next result needs it. One headline, one argument: in a short talk,
give depth to the part that carries it and one slide to the other.

## Formats

- **Under 15 minutes.** One message and one main exhibit: question and answer, why it matters,
  design or model on one slide, exhibit, one support, takeaway. No roadmap, literature or data
  detail. The [AEA lightning rounds](https://www.aeaweb.org/news/assa-2027-lightning-rounds) give
  7 minutes.
- **Conference, 15–45 minutes.** The headline should land by minute 3 in a short slot and
  minute 5 in a longer one.
- **Seminar, 60–90 minutes.** Question, answer and contribution on screen by
  about minute 5; setup by minute 10 (Piazzesi's Sargent rule). Do not count on a quiet
  start: in the study above the first question came after about 7 minutes; seminars had 26
  questions, job talks 35. Mark the slides you will skip if late, and say at each turn where
  the talk stands.
- **Job talk.** Within five minutes: the exciting thing they learn and the
  clever approach you took (after Startz). Pitch to smart generalists:
  accessible start, one technical dive, back to what everyone can use. Before
  the extensions, place one synthesis slide on which the talk could end
  (Zwick). Prepare the 20–30 likeliest questions. A closing slide on future
  research uses only the author's own plans.
- **Working or expert meeting.** If the room has seen the work, open with what has
  changed since. If you came for advice, end on the questions you want answered.
- **Remote or hybrid.** Agree on question breaks and who watches the chat, and send the PDF
  ahead. Point by highlighting on the slide; nobody sees a laser pointer.

## Changing the length

1. Work out the target number of main slides from the new clock. Show the
   author a keep, merge, backup or cut table that reaches it. A new order
   without cuts is not a plan for a shorter slot.
2. **Shorten by moving whole slides below `\appendix`, unchanged,** in a copy or in the
   author's master deck. Thinning every slide keeps the topics and loses the reasons.
   Name every slide that goes. A moved slide works better without clicks; propose that.
3. Ask which steps the main claim can stand without. Usual first cuts: background and
   literature, summaries that repeat a slide, side results, data and calibration detail,
   proofs and robustness. Merge several versions of one result. Keep the headline, the setup
   it needs, the main result, the one check it rests on, and the sentence that says why the
   next slide follows.
4. In the same step, give each moved slide a Back button and a button on the
   slide it supports, and repair the links that pointed to it.
5. Read each kept slide as if the cut ones did not exist. Is every name, color,
   symbol and scenario introduced before it is used? Does anything point to what is gone:
   "Case 1" without a second, "as we saw", a color or symbol nobody uses again? Does a
   main slide still show what the opening promises? If not, propose the smallest line that does.
   A true clause of the conclusion may stay when its slide is now a backup. Keep the paper's
   central exhibit in the main talk. The slide total must not count backups.
6. To lengthen, first deepen the main result: how the comparison works or which step carries
   the proof, the strongest other explanation and the evidence on it, the mechanism. Then
   add the steps a newcomer lacks: the question, a small example. Bring in the backups this
   room would ask for. More words on the same slides are not a longer talk.
7. For another kind of room (another row of the audience table), or when the slides that are
   left no longer make one argument, plan a new path and take over the slides that serve it:
   a 15-minute version is another talk about the same paper. Another venue of the same kind
   and length keeps the path.
