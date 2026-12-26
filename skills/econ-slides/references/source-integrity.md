# Source integrity: claims, conflicts, and the numbers pass

Paper prose is a claim. Assignment rules, exhibits, table notes, units, and
algebra are the evidence. This pass decides what the talk may say. It does not turn
an author's talk into a referee report.

## Contents

- The claim ledger
- Problems in the paper go to the user
- Words that match the evidence
- Causal designs
- Models, mechanisms, and policy arithmetic
- Numbers pass
- Quotations, literature, and outside facts

## The claim ledger

Before the outline, give each planned headline a row in `structure-plan.md`: the
claim in one sentence, its best evidence with table, figure, or proposition and
page, and a status.

- **Supported:** the evidence warrants the wording.
- **Descriptive only:** the pattern is real; the design does not make it causal.
- **Intuition:** a reason the paper gives but does not show. It may explain a
  result; it is never the headline.
- **Conflicted:** prose, units, algebra, or two exhibits disagree. Use what the table or
  data establishes, weaken the claim if needed, and give the user both versions; dropping
  one hides the problem.
- **Excluded:** an untraceable number, an invalid step, or evidence the materials do
  not contain. Leave it out and say why.

## Problems in the paper go to the user

Report every error and mismatched number in the paper, and the weak spots of the claims you
show, in your message, one line each: where, what it says, what the evidence says, what the
slide shows. Answers for the Q&A go into the script, if there is one. Do not put errors on
the authors' slides, main or backup: a room that sees a correction discusses the correction.
How sure a shown estimate is does stand there, in neutral words. Discussant slides are
different: there, a problem that changes the result is a comment (`discussant.md`).

One case belongs in an author talk: a limitation that would make the headline false if left
out. State it once, as a fact about the data, beside the exhibit it limits ("Hiring was
rising before the reform too"); elsewhere a verb that claims no more is enough. A
descriptive paper says once that it is descriptive. Repeated, a disclaimer takes the place
of the result. If a problem overturns the headline, stop and ask the user which talk they
want to give. With nobody to ask, a new talk uses the wording the evidence supports, and the
question comes first in your message.

## Words that match the evidence

- *Associated with* does not become *raises*; *consistent with* does not become
  *confirms*. Speech may simplify a claim, never strengthen it.
- Report an estimate in a plain sentence, with the verb its design allows and its scope
  once: "Hiring is 3% higher after the reform". If the interval includes zero, or theory
  allows both signs, say that, and what the sign depends on. Keep "may" for an untested
  mechanism or a forecast.
- An implication has the status of the result under it. If that result is
  descriptive, avoid "drives", "raises", and "gains".
- A condensed sentence keeps the method right: an estimated object is not a calibrated one,
  an exposure measure is not a take-up measure.
- A cut that was one of many is exploratory; say so (`design-checks.md` §Multiple
  testing).

## Causal designs

Before a causal verb, check in the source:

1. **Assignment.** What decided who was treated, when, and how much? A schedule set
   in advance is not exogenous if it used projected outcomes.
2. **Estimand.** Treatment, outcome, unit, sample, and comparison group are named
   correctly. Availability is not take-up; a surviving panel is not the population.
3. **Diagnostics.** Read the plotted coefficients, not the caption.
4. **Estimator and inference** fit the assignment. Open the design's card in
   `design-checks.md`.

## Models, mechanisms, and policy arithmetic

- A theoretical result holds under the conditions the paper states. Check whether a
  local result is being told as a global one.
- Heterogeneity is consistent with a channel; it does not identify it unless the
  evidence rules out the alternatives.
- Policy arithmetic keeps its units step by step in the source comment or the note.
  An output effect is not a TFP, revenue, or welfare effect. State the assumption it
  rests on, and label an example as an example; beside a measured number it comes from the
  same evidence.

## Numbers pass

After drafting, and again after any change to the results:

1. Run `scripts/check_numbers.py build/talk.pdf paper.pdf` on the **final** deck and
   trace each number it lists as missing from the paper. For the script,
   `check_script.py` lists spoken numbers that no slide shows.
2. If it prints a note, compare the numbers it names by eye. A number it finds may still be
   the wrong one. Open each headline number at the place `--all` gives. By eye, check sign,
   unit, comparison ("twice", "largest"), sample, date, and causal verb. Let a reader who
   has not seen the drafting do it when you can: *match*, *mismatch*, or *not found*, with
   the location.
3. Compare every quantity shown more than once, in deck and script: one value, unit,
   rounding, sample, and version of the results. A number the paper does not print must fit
   the related ones.
4. When a headline number changes, find out why (new data, a corrected error) and
   tell the author. If you cannot, ask which result stands.

## Quotations, literature, and outside facts

- Quote word for word, with speaker, occasion, and date; mark cuts with an ellipsis.
- A fact from outside the paper carries its source and data year on the slide.
- Check author, year, and venue of a cited work; reference lists can be wrong. If you cannot
  check a detail, name the authors without it and tell the author: which papers are closest
  is their decision. Leave out an unchecked "first", "only", or "largest".
