# Evals

Twelve trigger cases for `claude plugin eval`: seven requests econ-slides should
handle (a one-slide edit, new numbers, a check, a new talk when a deck exists, a
paper to a talk, discussant slides, a shorter version) and five it should leave
alone (a table in the paper, a paper's discussion section, a PowerPoint deck, an
introduction, a referee report). The second group follows the limits in the
description: other slide programs are out of scope, the paper belongs to
econ-write, and referee reports belong to econ-review.

One content case, `edit-one-slide`, gives Claude a small deck and asks for one
shorter title. It passes only if the title changed and every other slide, also
one that is commented out, is as it was.

Run them from the repository root, before and after any change to the skill's
`description`:

```bash
claude plugin eval . --tag trigger --runs 3
claude plugin eval . --tag content --runs 3 --ablation none --scaffold --allow-tools Edit Write
```

`--scaffold` runs the case's own `fixture.sh`, which writes the deck.

Each run is a full Claude Code session on your own credentials. Results go to
`evals/results/`, which is ignored by git.

There is no CI job for these: every run is a paid session.
