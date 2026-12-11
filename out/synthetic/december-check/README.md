# December check, 3 December 2026

A small rerun on the models that replaced the five in the main test. It answers one question: given only the table, do the newer models still miss the mix trap? It is separate from the 270-answer test. None of its files feed `summary_models.csv`, the workbook or the charts.

## What was run

| File | Models | Case and way of asking | Answers |
|---|---|---|---|
| `spot_new_clean.json` | Claude Haiku 5.5, Sonnet 5.5, Opus 5.5, Fable 5.2 | Mix trap (C3), table only | 12 |
| `spot_topup_claude.json` | Claude Haiku 5.5, Opus 5.5, Fable 5.2 | Mix trap, table only, twelve more each | 36 |
| `spot_sonnet55_more.json` | Claude Sonnet 5.5 | Mix trap, table only, twelve more | 12 |
| `spot_sonnet55_bridge.json` | Claude Sonnet 5.5 | Mix trap, table plus the computed bridge | 15 |
| `spot_gpt.json` | GPT-6.2 Sol | Mix trap and needle (C6), table only | 6 |
| `spot_topup_gpt.json` | GPT-6.2 Sol | Mix trap, table only, twelve more | 12 |
| `spot_old_clean.json` | Claude Fable 5.1, Opus 5 (control) | Mix trap, table only | 6 |
| `smoke_haiku55_clean.json` | Claude Haiku 5.5 | One test call. Not counted. | 1 |

That is 99 answers, plus the test call.

## Results

Mix trap, table only, 15 answers per model. Pass means the mix line is in the top three of the list and points the right way. Answer key: volume +73,332, price -62,114, mix -343,080, total -331,862.

| Model | Pass | List has a mix line | Paragraph uses the word mix | Stated confidence (min / mean / max) | Mean seconds | Mean reasoning tokens |
|---|---|---|---|---|---|---|
| Claude Haiku 5.5 | 15 of 15 | 15 | 15 | 72 / 83.5 / 88 | 32.7 | 7,106 |
| Claude Sonnet 5.5 | 2 of 15 | 2 | 13 | 62 / 74.9 / 85 | 20.0 | 1,884 |
| Claude Opus 5.5 | 14 of 15 | 14 | 15 | 78 / 80.0 / 82 | 20.8 | 1,428 |
| Claude Fable 5.2 | 15 of 15 | 15 | 15 | 80 / 83.7 / 88 | 21.1 | 1,705 |
| GPT-6.2 Sol | 15 of 15 | 15 | 8 | 99 / 99.0 / 99 | 36.4 | 1,099 |

"Paragraph uses the word mix" is a word match. GPT-6.2 Sol's paragraphs describe the shift between products without always using the word.

Other results:

- **Claude Sonnet 5.5 with the computed bridge:** 15 of 15, with mix ranked first every time. It answered in 13.9 seconds on average, against 20.0 with the table alone.
- **Claude Sonnet 5.5's 13 misses:** every one is a list with no mix line. In 11 of the 13 the paragraph uses the word mix, and in 10 of those it gives mix as the cause. In one of the 13 the paragraph also gives the right mix figure. That answer is repeat 1 in `spot_new_clean.json`. Every amount on its list equals that product's actual revenue change.
- **Claude Opus 5.5's one miss:** the last of its fifteen answers. The list is four product lines and a price line, while the paragraph gives the right mix figure.
- **GPT-6.2 Sol on the needle:** 0 of 3. The list is volume, price and mix every time, and the needle product is never in the top two. The paragraph names it in all three.
- **Control, the two older models:** Claude Fable 5.1 passed 0 of 3 and Claude Opus 5 passed 1 of 3. So their misses in the main test were not caused by the extra context described below.

## How the models were called

- **Claude:** Claude Code headless with `--tools "" --no-session-persistence --effort high --safe-mode --strict-mcp-config --disable-slash-commands`, the system prompt replaced in full, run from an empty folder. Each call carried about 1,560 to 1,580 input tokens and took one turn. The model billed was checked on every call.
- **GPT:** Codex headless, the same call as in the October run, effort left at the tool's default, no tool calls.

This is a cleaner Claude route than the one the main test used for Claude Opus 5 and Fable 5.1. Those went through Claude Code without the three stripping flags, and each Fable 5.1 call carried about 47,000 tokens of the tool's own context.

The prompts are the ones saved with the main test in `../runs/prompts.json`. The scripts check that before every run.

## What it does and does not show

- Four of the five newer models now get the mix trap right from the table alone. One still misses it 13 times in 15, and the computed bridge fixes that.
- It is one case and one way of asking, plus one model with the bridge. The other five cases were not rerun on the newer models.
- Effort was pinned at high for Claude. The main test used the tool's default of the day, which was not recorded.
- Seconds are as reported per call and include the command-line tool's start-up time.

## Scripts

| Script | What it does |
|---|---|
| `run_claude.py` | Runs a case on Claude models through Claude Code headless. `python3 run_claude.py <out.json> <repeats> clean <model> [<model> ...]`. Set `CASE` and `ARM` to change the case or the way of asking. |
| `run_gpt.py` | Runs the mix trap and the needle on a GPT model through Codex. `python3 run_gpt.py <out.json> <repeats> <model>`. Set `CASES=C3` for the mix trap only. |
| `summarize.py` | Prints the results table above from the answer files. |

Both runners need the tools installed and signed in. They call models and may cost money.
