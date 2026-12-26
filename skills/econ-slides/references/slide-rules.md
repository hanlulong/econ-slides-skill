# Slide rules

The conventions of a deck the author stands behind come first: there use this file only for
the slides you were asked to change. An unreviewed draft keeps its theme and macros; its
layout follows the speaker's last talk (`--style-of`), then this file.

## Contents

- Titles and headlines
- "This paper" and the conclusion
- Words on the slide
- Names and notation
- Layout and spacing
- Type size and contrast
- Color
- Clicks and builds
- Equations

## Titles and headlines

- A title states the message ("Effects build over three years"), asks the question the slide
  answers, or names the object ("Data", "Model fit") when a message does not fit.
- One line by default, because the room reads it first; two, broken at a phrase, when one
  would lose who, or compared with what. Sentence case.
- Method, sample, units, and interval convention go in `\framesubtitle` or on the axis,
  unless the method is the contribution. "Proposition 2" may stand beside the message,
  never instead of it.

**Headline tests,** for a title that asserts something:

1. Does it say what happens and in which direction, or what holds under which condition?
   Where the tool is the contribution, say what it lets us see.
2. Is it true in every case on the slide, and does it match the numbers under it? If the
   evidence does not carry a causal verb, change the verb and keep the number.
3. For a finding: could someone in the room have expected otherwise? If not, say how much,
   for whom, or compared with what. A title on data or design may state a plain fact.

The claims to take home answer one question, so that the room hears one list. Give the
main number with one comparison, in the title or the line below.

| Weak (all examples invented) | Why | Better |
|---|---|---|
| Commuting costs matter for wages | no direction | Wages rise where commuting gets cheaper |
| We develop a new measure of housing search | an activity | Renters search half as long as buyers |
| Later buses help students | the figure shows a difference, not its cause | Attendance is higher where the first bus comes later |
| Policy has heterogeneous effects | nobody disagrees | The subsidy raises hiring at new firms; at old firms we find no clear change |

## "This paper" and the conclusion

- Give the answer right after the opening, normally on the second content slide: until then
  listeners do not know what to listen for. Later only if they first need an example or an
  object of the model.
- At most three findings, the main one first: that is what a listener carries away.
  Under each, what supports it: a number, a comparison, or the force behind it.
- **The conclusion is not a copy of that slide:** the room has now seen the evidence. Give
  the answer under the same names, one line each, without what stood below, in at most three
  points. Then say what follows, as the paper's own conclusion puts it. Another implication, also
  one from an earlier talk, is one more claim to defend: propose it in your message.
- It brings no new evidence. Links to backups are small, at the edge or on an index after
  it.

## Words on the slide

**When a line is too long,** in this order: (1) drop "the", "a", and filler, then a clause,
where the meaning stays the same ("a few" is not "few"); keep the words that say who, and
compared with what; (2) move the detail to a nested line, the subtitle, a backup, or the
script (no script: list it in your message); (3) break it into two balanced lines at a
phrase; (4) split the slide. **Never shrink, scale, or squeeze one line to make it fit**
(`\footnotesize`, `\scalebox`, `\resizebox`, negative space): the back row cannot read it.

**Never cut** what the room came for: for economists the key equation, exhibit, or step of
the proof, the mechanism, and the size or condition; for a policy room the mechanism in
words and the size. If it takes more than one look, one plain line says where to start.
**Cut first** what the room can already see: restated titles, readings of visible cells.

**Not on the screen,** because the room cannot use it:

- pointers into a paper the room does not have ("Table 5", "Section 4"). A discussant
  may use them;
- how the result was produced (solver, tolerances, software), unless that is the
  contribution or changes the reading;
- repeated hedges and defenses; give the scope once, beside the number;
- small notes at the foot: a larger note only takes room from the exhibit, so ask first
  whether it is needed. Data source and sample at first use stay, and what parentheses and
  bands are, citations, and a notice your institution requires. Units go in the header,
  definitions in the label.

A listener who drifted for 30 seconds (Tabarrok), or the room after a question, must be able
to catch up from the slide alone.

**Read each new line aloud.** Would the author say it to a colleague? An abstract subject, a
stack of nouns, or a label you coined says no. Then say it plainly, in the paper's terms and
with the same strength.

**Style.** Verbs, concrete nouns, sizes; a unit on every number, and no more digits than the
comparison needs. No full stop at the end of a bullet, reading, or label: it is a line to
look at, not a sentence in a paragraph. Definitions and propositions are sentences and keep
their stops and articles: "an equilibrium" and "the equilibrium" are different claims. Cut
what sells instead of telling: praise ("crucial"), or a line that would fit any other talk.
Nobody learns from it. One idea per line. A dash between two clauses hides how they are
related: write the word it replaces ("because", "but"), make two lines, or drop the
afterthought.

## Names and notation

- One name per object, also in legends and buttons: the paper's or the literature's rather
  than a new one.
- Test each special term as an outsider: what would they hear? Could it mean its opposite?
  Is the noun complete ("mobility" of whom, "inequality" in what)? Fix it at first use, or
  rename it.
- Recurring items keep one order, unless the ranking is the message.
- Define each key symbol on the slide that uses it, inside a sentence about the
  economics: "$\kappa$ governs how fast workers change jobs", not "$\kappa$ is a
  parameter". Repeat it after a few slides. Leave logs, expectations, and OLS
  notation alone. A symbol nothing later uses goes; say what was left out.
- **A measure or mechanism new to this room comes with one concrete case** the first time:
  who does what, and the one thing that changes. A formula then names something they have
  seen. Take it from the paper or an earlier talk; call an invented one an example on the
  slide, and name it in your message.
- An edit brings in no new symbol. After a slide is moved or cut, check that each
  name, color, and symbol still has its first definition.

## Layout and spacing

- **One column by default:** one path is easier to follow while listening. Put things side
  by side when seeing them together is the point (panels, before/after, opposing forces).
  Text goes below an exhibit, beside it only if the exhibit keeps full type size and stays
  the main thing.
- **A box, card, tint, or patch behind words says "this is another kind of thing":** a
  definition, a theorem, the main result, one of two cases. If the words mean the same
  without it, use plain text; for stress, bold or a word color.
- One to four top-level bullets, two levels at most: more is a page to read, not to look at.
- **An arrow in front of a line says "therefore".** At most one per slide, on the last line,
  for what follows from the lines above; on every bullet it says nothing. Arrows inside a
  formula, a chain, or a diagram are fine, and an author's own arrows stay.
- **Spacing follows meaning:** wide between ideas, tight within one. Often cramped: under
  the title, above a table, before a box; often loose: after a displayed equation.
- **Room to spare?** Enlarge the exhibit, open the spacing, consider a merge, or bring back
  a mechanism, comparison, or size this room would ask for. Otherwise leave it empty.

## Type size and contrast

- Size shows role, and each role has one size through the deck. Body text and key
  numbers: `\small` or larger. Table cells: `\footnotesize` at the smallest.
  `\scriptsize` is for sources, citations, and buttons. Nothing smaller, and
  nothing under 6 pt as displayed, text inside figures included.
- Words need a contrast of at least 4.5:1 with their background. Bright line
  colors often fail; `themes/README.md` lists the bundled text colors.

## Color

- One color per concept in text, equations, tables, and figures. Benchmark objects stay
  black or gray; the object the talk is about gets a color, and groups that are compared get
  one each. Name the colors once in the preamble (`\colorlet{cTreat}{cAccentA}`).

- At most three concept colors on a slide, since nobody remembers more meanings, and only on
  terms that come back. Words beside a chart take the color of the bar or line they
  describe.
- Color is never the only cue: add a direct label, line style, or marker. No red-green
  pairs. A reused paper figure keeps its colors; match the nearby words or leave them black.

## Clicks and builds

- One view is the default: a click costs time and can fail. Use one where the room, which
  reads ahead, must take in one thing before the next: axes, then data; prediction, then
  result. What is compared appears together: opposing forces, terms of a formula, parts of a
  total.
- One bullet per click only if the author presents that way.
- Earlier evidence stays visible and nothing jumps: fix axes, table size, and boxes
  (`overlayarea`). Every view looks finished: if reserved height or hidden table rows leave
  a hole, use a `[t]` frame with complete versions, the growing part last.

## Equations

- One to three displays, each after a line that says what it is for, and in the simplest
  form that carries the argument, since the room tries to read every symbol. Say on the
  slide what is left out ("up to a positive constant"); the full version goes to a backup.
- Name terms in place, with the sign when it drives the argument:
  `\underbrace{...}_{\text{adjustment cost $>0$}}`.
