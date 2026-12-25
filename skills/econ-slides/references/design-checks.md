# Design checks: what each design owes the audience

Read only the card for this paper's design. A card says what the design or result
slide must show, how to test it, and the usual overclaim. Cards check the paper;
they never license an estimate or diagnostic the paper does not report. If a
required object is missing from the source, say so in the delivery note.

## Contents

- Difference-in-differences and event studies
- Regression discontinuity
- Instrumental variables
- Shift-share (Bartik) designs
- Synthetic control
- Randomized experiments and pre-registration
- Time series and impulse responses
- Models and scenarios
- Multiple testing
- References

## Difference-in-differences and event studies

- **Show:** the comparison (which units, which dates), the base period, the
  event-study path with intervals, and the estimator.
- **Pre-trends:** visible pre-trends overrule prose that denies them. Flat leads do
  not prove the opposite: they are a partial check with low power (Roth 2022). A
  sensitivity analysis (Rambachan and Roth 2023) goes in a backup if the paper has
  one. Read plots from the newer estimators on their own terms (Roth 2024).
- **Staggered timing with a static two-way fixed-effects (TWFE) headline:**
  - The coefficient averages all two-by-two comparisons, including some that use
    already-treated units as controls (Goodman-Bacon 2021). Some of the underlying
    group-by-period effects can get negative weight (de Chaisemartin and
    D'Haultfœuille 2020), so it can be biased, even in sign, when effects differ or
    grow. Leads and lags in a TWFE event study can be contaminated too (Sun and
    Abraham 2021).
  - Propose as headline the robust estimates the paper reports (Callaway and Sant'Anna 2021;
    Sun and Abraham 2021; Borusyak, Jaravel and Spiess 2024), or its comparisons with
    not-yet-treated units, and call the static coefficient a regression-weighted summary.
  - If the static coefficient lies outside the range of the post-treatment or cohort
    estimates, mark it `conflicted (estimator)` in the ledger, do not call it "the
    average effect", and tell the user.
- **Overclaim:** "pre-period coefficients test (or validate) parallel trends".

## Regression discontinuity

- **Show:** the running variable, the cutoff, a binned scatter with local fits on
  each side, the bandwidth and polynomial order, and the manipulation and balance
  checks the paper reports.
- **Fits and inference:** local linear or quadratic, not global high-order polynomials
  (Gelman and Imbens 2019); robust bias-corrected intervals when the paper has them
  (Calonico, Cattaneo and Titiunik 2014).
- **Overclaim:** a local effect at the cutoff told as an effect for everyone.

## Instrumental variables

- **Show:** the first stage (coefficient and strength), the reduced form when the
  paper has it, and the exclusion restriction in one plain sentence.
- **Inference:** with one instrument, ordinary t-ratios can mislead badly; show the tF
  adjustment (Lee, McCrary, Moreira and Porter 2022) or Anderson-Rubin intervals when
  the paper has them.
- **Overclaim:** the effect for compliers (Imbens and Angrist 1994) told as the effect
  for everyone.

## Shift-share (Bartik) designs

- **Show:** the shares, the shocks, and which of the two carries the identification.
- **Two readings:** exogenous shares (Goldsmith-Pinkham, Sorkin and Swift 2020) or
  quasi-random shocks (Borusyak, Hull and Jaravel 2022). Show the diagnostics that
  belong to the paper's reading.
- **Overclaim:** treating the instrument as exogenous by construction.

## Synthetic control

- **Show:** treated and synthetic paths with the pre-treatment fit, donors and
  weights, and the placebo comparisons used for inference.
- **Needs:** a good pre-period fit, a suitable donor pool, no spillovers to donors
  (Abadie 2021).
- **Overclaim:** ordinary standard errors from one treated unit.

## Randomized experiments and pre-registration

- **Show:** the randomization unit, balance and attrition, and whether the estimate is
  intent-to-treat or treatment-on-the-treated.
- **Registration:** trials may be registered "during any phase" (AEA RCT Registry), so
  registration alone does not show that an outcome was chosen in advance. Check the
  date and whether a pre-analysis plan exists, and separate planned from exploratory
  outcomes.
- **Overclaim:** an exploratory subgroup told as a planned test.

## Time series and impulse responses

- **Show:** the shock and what identifies it in one sentence, its size and unit, the
  horizon, and the level of the bands.
- **Compare like with like:** two responses share a panel only with the same shock
  size, horizon, and bands. Local projections and VARs estimate the same responses in
  population; differences come from lag length, sample, and precision (Plagborg-Møller
  and Wolf 2021).
- **Overclaim:** a band that includes zero told as "no effect"; a peak response told as
  the average one.

## Models and scenarios

For counterfactuals, two versions of a model, or a structural result.

- **Show:** the baseline, the alternative, what both are matched to (with the moment),
  what is held fixed, and **the one thing that differs**.
- **Fairness test:** if the two cases differ in more than the object of interest,
  the gap is not evidence about that object. Name every difference, or ask.
- **One baseline** through the talk: listeners keep one reference point. Compute
  all cases the same way, unless that gap is the result.
- **What makes it tick:** say in words which force drives the result, and which data
  feature pins down the parameter behind it. Keep "is identified by" for the formal
  claim (Andrews, Gentzkow and Shapiro 2020). Say whether a moment the model misses
  matters for the result.
- **Overclaim:** crediting the gap to one feature when another also changed.

## Multiple testing

- When a supporting claim is a subgroup or a secondary outcome, record whether it was
  planned and how many alternatives the paper reports. Show the adjustment if the
  paper has one (List, Shaikh and Xu 2019); otherwise call it exploratory.
- **Overclaim:** the one significant cut out of many as a headline.

## References

- Abadie (2021), Using Synthetic Controls, *J. Economic Literature* 59(2), 391–425.
- AEA RCT Registry policy, https://www.aeaweb.org/journals/policies/rct-registry.
- Andrews, Gentzkow and Shapiro (2020), Transparency in Structural Research, *J.
  Business & Economic Statistics* 38(4), 711–722.
- Borusyak, Hull and Jaravel (2022), Quasi-Experimental Shift-Share Research Designs,
  *Review of Economic Studies* 89(1), 181–213.
- Borusyak, Jaravel and Spiess (2024), Revisiting Event-Study Designs, *Review of
  Economic Studies* 91(6), 3253–3285.
- Callaway and Sant'Anna (2021), Difference-in-Differences with Multiple Time Periods,
  *J. Econometrics* 225(2), 200–230.
- Calonico, Cattaneo and Titiunik (2014), Robust Nonparametric Confidence Intervals for
  Regression-Discontinuity Designs, *Econometrica* 82(6), 2295–2326.
- de Chaisemartin and D'Haultfœuille (2020), Two-Way Fixed Effects Estimators with
  Heterogeneous Treatment Effects, *American Economic Review* 110(9), 2964–2996.
- Gelman and Imbens (2019), Why High-Order Polynomials Should Not Be Used in Regression
  Discontinuity Designs, *J. Business & Economic Statistics* 37(3), 447–456.
- Goldsmith-Pinkham, Sorkin and Swift (2020), Bartik Instruments, *American Economic
  Review* 110(8), 2586–2624.
- Goodman-Bacon (2021), Difference-in-Differences with Variation in Treatment Timing,
  *J. Econometrics* 225(2), 254–277.
- Halvorsen and Palmquist (1980), The Interpretation of Dummy Variables in
  Semilogarithmic Equations, *American Economic Review* 70(3), 474–475.
- Imbens and Angrist (1994), Identification and Estimation of Local Average Treatment
  Effects, *Econometrica* 62(2), 467–475.
- Lee, McCrary, Moreira and Porter (2022), Valid t-Ratio Inference for IV, *American
  Economic Review* 112(10), 3260–3290.
- List, Shaikh and Xu (2019), Multiple Hypothesis Testing in Experimental Economics,
  *Experimental Economics* 22(4), 773–793.
- Plagborg-Møller and Wolf (2021), Local Projections and VARs Estimate the Same Impulse
  Responses, *Econometrica* 89(2), 955–980.
- Rambachan and Roth (2023), A More Credible Approach to Parallel Trends, *Review of
  Economic Studies* 90(5), 2555–2591.
- Roth (2022), Pretest with Caution, *American Economic Review: Insights* 4(3), 305–322.
- Roth (2024), Interpreting Event-Studies from Recent Difference-in-Differences Methods,
  arXiv:2401.12309.
- Sun and Abraham (2021), Estimating Dynamic Treatment Effects in Event Studies with
  Heterogeneous Treatment Effects, *J. Econometrics* 225(2), 175–199.
