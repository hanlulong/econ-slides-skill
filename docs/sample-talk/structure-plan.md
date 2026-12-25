# Structure plan: Broadband Expansion and Small-Firm Productivity, 30-minute session

The plan of the sample talk, made with
[`templates/structure-plan.md`](../../skills/econ-slides/templates/structure-plan.md).
The paper and its authors are invented, so "decided" means decided by whoever made
the sample.

## Decisions in force

Mode: apply | Reference version: `conference-30min.pdf` | Talk: July 2026

| Subject | Decision | Rejected, and why |
|---|---|---|
| Headline | Small firms are more productive after broadband arrives | "Broadband raises productivity by 3.4 percent": causal, and it is the regression that comes out low |
| Second result | The difference is larger for communication-intensive firms | "The data confirm the outsourcing channel": the data do not show tasks moving |
| Main number | 3 to 7 percent, the range of the five cohorts in Figure 3 | 3.4 percent as "the average effect": connected places serve as controls in it |
| Second number | 2.7 and 4.0 percent, always called predicted | bars for these two numbers: they would hide that there are no standard errors for them |
| Rise before arrival | in the title of slide 7, once | a caveat on every slide |

| Kind | Exact words, or the choice | Where | Reason | Who, date |
|---|---|---|---|---|
| keep | Does broadband make small firms more productive? | slides | plain words, no city network | maker, July 2026 |
| avoid | municipal broadband | all | often means a network that a city owns | maker, July 2026 |
| avoid | first causal evidence | all | the comparison is descriptive | maker, July 2026 |
| avoid | cost-effective | all | the inputs are not reported | maker, July 2026 |
| avoid | wave | all | say cohort | maker, July 2026 |

Also no "effect" for an estimate; read for it, because "fixed effects" is fine.

## Talk

- Room: economists from other fields. The question comes in plain words, each symbol
  is explained, and one invented firm with ten people runs through the script.
- Clock: whole session of 30 minutes, about 21 minutes of speech, 10 main slides
- Earlier decks, scripts, recordings: none
- Question: does broadband make small firms more productive?
- Answer: firms have 3 to 7 percent more value added per worker after broadband
  arrives, in all five cohorts that can be compared with later ones
- Mechanism: broadband makes distant specialists cheap enough, so firms hand
  communication tasks to people who do them better
- New against the closest papers: small firms only, and which kind of work makes the
  difference
- What the room must know before the first result: the order of the rollout, the
  comparison with places that are still waiting
- First objections: early places were growing anyway (slide 7, and "Rollout order");
  one regression with staggered timing is biased (slide 5, and "One regression for all
  cohorts"); communication intensity may stand for something else (script, last page)

## Claims

| Claim, as it appears | Best evidence and location | Status | Appears on |
|---|---|---|---|
| Small firms are more productive after broadband arrives, 3 to 7 percent | Figure 3, p. 8: five bars from 0.034 to 0.064 log points, read from the figure | descriptive only | 2, 6, 10, script |
| Productivity rises before arrival and jumps at arrival; the largest step is the year of arrival | Figure 2, p. 7, read from the figure; the text on p. 6 denies the early rise | supported by the figure, conflicts with the text | 2, 7, script |
| The difference is larger for communication-intensive firms | Table 4, col. (1), p. 9 | descriptive only | 2, 9, 10, script |
| Predicted: 2.7 percent at low, 4.0 percent at high intensity | Table 4 with mean and standard deviation from Table 1; arithmetic in `results.tex` | derived | 2, 9, 10, script |
| Firms with more communication tasks gain more | Proposition 1, pp. 2 and 3 | supported, for firms that switch | 8 |
| Places with strong projected growth came first | Section 4.1, p. 4 | supported | 7, "Rollout order", script |
| To judge a rollout, ask which firms it reaches | our sentence, follows from Table 4 | intuition | 10, script |
| The program repays its cost within six years | Section 7, p. 9, inputs not reported | excluded | nowhere |

## Slides

| # | Title | Exhibit and its source | What the audience learns | Seen and fixed |
|---|---|---|---|---|
| 1 | Does broadband make small firms more productive? | text | why a distant specialist matters to a small firm, and why the answer is hard | citations moved to their own line |
| 2 | This paper | text | both results with their numbers | first line shortened to one line |
| | Roadmap | text, not counted | ten seconds | |
| 3 | Broadband reached all 284 municipalities between 2011 and 2018 | Figure 1, p. 5 | where the comparison comes from | axis text was small and in another font: set again in the slide font at the paper's tick marks, here and on 6 and 7 |
| 4 | Data | text | outcome, broadband date, communication intensity | mean and standard deviation added, slide 9 needs them |
| 5 | We compare connected firms with firms that are still waiting | equation (6), p. 6, without controls | who is compared with whom | labels under the equation ran into each other |
| 6 | Productivity is higher in every cohort we can compare | Figure 3, p. 8 | the main result | figure touched the subtitle; the line under it relied on intervals whose level the paper does not state |
| 7 | Productivity rises before broadband arrives, and jumps when it does | Figure 2, p. 7 | when the gap opens, and what was there before | figure touched the subtitle |
| 8 | In the model, firms with more communication tasks gain more | condition (2) in two rows, p. 3 | who hands over tasks, and why that pays | double inequality split into before and after; $\phi w$ is now headed "in-house, same quality" |
| 9 | In the data, communication-intensive firms show a larger difference | Table 4, p. 9, cut to three estimates | how large the difference between firms is | bar chart replaced by a table with standard errors |
| 10 | Conclusion | text | both results again, then what they change | |

## Names

| Object | One name for slides, legends, buttons and speech | Color | First shown on |
|---|---|---|---|
| Fiber backbone in commercial service | broadband, connected | teal, as in the paper's figures | 1 |
| Places connected in the same year | cohort | | 2 in speech, 3 on the slide |
| Wage-bill share of communication jobs | communication intensity, $\theta_i$ | blue | 4 |
| The two-way fixed-effects regression | one regression for all cohorts | | 6, button |

## Backups

| Question it answers | Title | Button on |
|---|---|---|
| What is new? | Related literature | 1 |
| Who was connected first? | Rollout order | 3 and 7, with one return button for each |
| Who is in the data? | Sample | 4 |
| What does the standard regression give? | One regression for all cohorts gives about 3 percent | 6 |
| Where does the prediction come from? | Derivation | 8 |

## Log

- 0.4.0: rebuilt. The bar chart on slide 9 became a table, the regression backup was
  dropped because it repeated that table, and the headline number changed from the one
  regression to the range of the cohorts.
