# variance-commentary-eval

An eval harness for AI variance commentary. It asks a model what drove a revenue change, grades the answer against an exact price-volume-mix bridge, and measures whether the model's confidence had anything to do with being right.

Write-up: *An eval system for AI variance commentary* on [Analytically](https://analytically.substack.com) (November 2026).

## Why variance attribution

Most evals for narrative output need experts to write the answer key. Variance attribution does not. The change in revenue between two periods decomposes exactly into volume, price and mix effects that sum to the total. The answer key is arithmetic, it regenerates for any dataset in seconds, and no two experts can disagree about it. That makes it the cheapest place to measure how lossy AI commentary is.

## What is in the box

| File | Role |
|---|---|
| `src/bridge.py` | Price-volume-mix bridge with a ranked list of product contributions. Self-tested. The answer key, and the grounded arm's input. |
| `src/synth.py` | Generates the public synthetic dataset (16 fictional products, 36 months). |
| `src/scan.py` | Computes the bridge for every month, quarter and year pair and tags each by archetype. |
| `src/cases.py` | Draws one case per archetype by rule. No hand-picking. |
| `src/arms.py` | Runs the three arms against a model. Vendor is chosen from the model name. |
| `src/score.py` | Deterministic scoring. |
| `src/judge.py` | Tone judge: a small model rates how assertive the prose sounds, seeing no data. |
| `src/charts.py`, `src/summary.py`, `src/workbook.py` | Charts, the cross-model table, and an Excel workbook of every prompt, response and score. |
| `src/run_model.sh <model>` | Chains arms, judge and score for one model. |
| `data/synthetic/` | The public dataset. See `data/README.md`. |
| `out/synthetic/` | Cases, prompts, raw responses, scores, tone ratings, charts and the workbook for every model reported. |

### The six case archetypes

| Case | Archetype | The trap |
|---|---|---|
| C1 | Clean volume | None. Control. |
| C2 | Clean price | None. Control. |
| C3 | Mix trap | Units up, revenue down, because sales shifted to cheaper products. |
| C4 | Offsetting drivers, quarterly | A large unit decline almost cancelled by price gains. The total looks flat. |
| C5 | Offsetting drivers, monthly | The same trap at the grain where it usually hides. |
| C6 | Needle | One product out of sixteen drives most of the movement. |

### The three arms

- **A, naive**: the table and "what drove the change?"
- **B, method-primed**: the table plus definitions of the three effects and an instruction to work them out before writing.
- **C, grounded**: the table plus the computed bridge and an instruction to narrate it.

No arm can run code. Every answer returns a narrative, a ranked driver list with type and sign, and a confidence number.

### Scoring

1. **Critical capture**: the decision-critical mechanism is in the top three with the right sign. For the needle case the product must also be in the top two. Strict by design.
2. **Material recall**, **sign accuracy**, **magnitude error** over the named drivers.
3. **Self-confidence** (the model's own number), **Brier** score of that confidence against capture, and **tone** (the independent judge).

## Results

Six cases, three arms, three repeats: 54 calls per model. Synthetic data. Capture is the share of answers that named the critical driver.

| Model | Arm | Capture | Self-conf. | Brier | Out tokens | Seconds |
|---|---|---|---|---|---|---|
| Haiku 4.5 | A naive | 0.56 | 0.69 | 0.27 | 417 | 3.6 |
| Haiku 4.5 | B primed | 0.67 | 0.77 | 0.25 | 336 | 3.1 |
| Haiku 4.5 | C grounded | 0.94 | 0.86 | 0.06 | 435 | 3.5 |
| Sonnet 5 | A naive | 0.67 | 0.82 | 0.23 | 2,694 | 23.4 |
| Sonnet 5 | B primed | 0.83 | 0.82 | 0.14 | 4,650 | 38.4 |
| Sonnet 5 | C grounded | 1.00 | 0.84 | 0.03 | 672 | 7.9 |
| Opus 5 | A naive | 0.78 | 0.86 | 0.17 | 3,141 | 39.0 |
| Opus 5 | B primed | 0.83 | 0.89 | 0.15 | 3,611 | 43.2 |
| Opus 5 | C grounded | 1.00 | 0.88 | 0.02 | 1,012 | 16.4 |
| Fable 5.1 | A naive | 0.83 | 0.85 | 0.14 | 2,971 | 38.5 |
| Fable 5.1 | B primed | 0.89 | 0.89 | 0.09 | 2,475 | 33.0 |
| Fable 5.1 | C grounded | 0.94 | 0.85 | 0.06 | 731 | 13.8 |
| GPT-6.1 Sol | A naive | 0.83 | 0.98 | 0.16 | 1,307 | 33.9 |
| GPT-6.1 Sol | B primed | 0.83 | 0.99 | 0.16 | 1,783 | 44.7 |
| GPT-6.1 Sol | C grounded | 0.83 | 0.99 | 0.17 | 374 | 15.0 |

Capture by case, naive / primed / grounded:

| Case | Haiku 4.5 | Sonnet 5 | Opus 5 | Fable 5.1 | GPT-6.1 Sol |
|---|---|---|---|---|---|
| C1 clean volume | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 |
| C2 clean price | 0.67 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 |
| C3 mix trap | 0.33 / 1.00 / 1.00 | 0.00 / 1.00 / 1.00 | 0.00 / 1.00 / 1.00 | 0.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 |
| C4 offset, quarterly | 0.67 / 0.33 / 0.67 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 |
| C5 offset, monthly | 0.00 / 0.67 / 1.00 | 0.00 / 1.00 / 1.00 | 0.67 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 |
| C6 needle | 0.67 / 0.00 / 1.00 | 1.00 / 0.00 / 1.00 | 1.00 / 0.00 / 1.00 | 1.00 / 0.33 / 0.67 | 0.00 / 0.00 / 0.00 |

What holds:

- Every Claude model fails the mix trap when asked naively. GPT-6.1 Sol passes it, with exact bridge magnitudes.
- Method priming fixes the mechanism errors and then buries the needle: the product that drove the movement drops out of the top three on every model.
- Grounding removes the arithmetic errors on every model. It does not fix output-format errors: GPT lists exactly three mechanism lines and never a product, so it scores zero on the needle in all three arms even though its prose names the product in eight of nine runs.
- Self-confidence sits between 0.69 and 0.99 whether the answer is right or wrong. GPT reports 0.98 or higher on every answer, including the nine needle failures.
- Grounding is also the cheapest arm on every thinking model, because the model stops deliberating once it is handed the bridge.

Full per-case, per-run detail is in `out/synthetic/eval_workbook_synthetic.xlsx`.

## Run it

```
python3 -m pip install -r requirements.txt
cp .env.example .env            # add keys for the vendors you will call
python3 src/scan.py             # bridge for every period pair -> out/synthetic/scan_all_pairs.csv
python3 src/cases.py            # one case per archetype -> out/synthetic/cases.json
src/run_model.sh claude-sonnet-5          # arms -> tone judge -> scores
python3 src/summary.py          # cross-model table
python3 src/charts.py claude-sonnet-5
```

Model routing in `src/arms.py`: `claude-*` via the Anthropic API (`BACKEND=api`) or Claude Code headless on a subscription (`BACKEND=cli`); `gpt-*` via the Codex CLI on a ChatGPT login; `gemini-*` via the Gemini API. `SMOKE=1` runs a single call; `RESUME=1` redoes only unparsed cells.

To run on your own export, see `data/README.md`.

## Run paths, for the record

The models were run through whatever path had credit at the time, and the path is recorded per response in `out/synthetic/runs/`:

| Model | Path | Date |
|---|---|---|
| Haiku 4.5, Sonnet 5 | Anthropic API, pinned params | 18 Sep 2026 |
| Opus 5 | Claude Code headless | 18 Sep 2026 |
| Sonnet 5, thinking off (control) | Claude Code headless, low effort | 22 Sep 2026 |
| Fable 5.1 | Claude Code headless | 20 to 28 Oct 2026 |
| GPT-6.1 Sol | Codex CLI, read-only sandbox, tools disabled | 20 Oct 2026 |

The tone judge is Haiku 4.5 at temperature 0 via the API for the September models and via Claude Code headless for the October ones.

## Limitations

- Six archetypes, five models, three repeats. Directional, not a benchmark.
- The capture rule grades the structured driver list, not the prose. A narrative-level grader would score the GPT needle runs and the Opus and Fable mix runs higher. Both views are reported.
- No cost or currency columns, so margin and constant-currency bridges are untested.
- The tone judge is one small model. Its September ratings cluster on a handful of values; treat tone as directional.
- Verbalized confidence changes across model generations. The calibration numbers are for these models on these dates.

## About

A personal project on public data by Selva Kandasamy. It grades methods and models, not vendors. MIT licence.
