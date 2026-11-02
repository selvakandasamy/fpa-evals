# Data

## `synthetic/volume_analysis_synthetic.csv`

The public dataset used for every result in this repo. Generated from scratch by `src/synth.py` with seed 5. It is shaped like a planning system's product-revenue export so that the same case-selection rules work on either.

- 16 fictional products x 36 months (FY21 Jan to FY23 Dec), 576 rows.
- Columns: Year, Month, Product, Volume, Selling Price, Promotion Spend, Revenue. Revenue = Volume x Selling Price on every row.
- Built-in structure: per-product price trends, seasonality and noise; one product surges in year 3 (the needle case), one loses share (the mix case), and a quarter where price gains almost cancel a unit decline (the offsetting cases).

Regenerate with another seed: `python3 src/synth.py 7`. The archetype rules in `src/scan.py` and `src/cases.py` will find the same kinds of cases in it, though not the same periods.

## Your own export

Put a file with the same seven columns at `data/raw/volume_analysis.csv` and run with `DATASET=real`. `data/raw/` and `out/real/` are git-ignored, so nothing from your system leaves your machine.
