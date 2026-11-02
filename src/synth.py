"""synth.py — generate a public, fictional dataset with the same shape as the source data
(products x months: units, avg selling price, promo spend, revenue) and enough structure
that the same archetype rules find every case type. Usage: python3 src/synth.py [seed]
Writes data/synthetic/volume_analysis_synthetic.csv in the 7-column source format."""
import sys, os, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MO = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
PRODUCTS = [  # name, base price, base monthly units, price trend/yr, promo level
 ("Handset Compact", 1150, 1400, +0.06, 22000), ("Handset Standard", 1250, 1250, +0.05, 20000),
 ("Handset Plus", 1000, 800, +0.04, 6000), ("Reader", 1150, 800, +0.05, 55000),
 ("Slate 8", 2100, 550, -0.01, 6000), ("Slate 10", 850, 500, +0.04, 5000),
 ("Notebook Std", 560, 600, +0.03, 50000), ("Notebook Custom", 1450, 400, +0.02, 20000),
 ("Netbook Std", 720, 300, +0.01, 7000), ("Netbook Custom", 700, 200, -0.01, 0),
 ("Ultrabook 13", 245, 170, +0.01, 14000), ("Ultrabook 15", 300, 110, +0.05, 7000),
 ("Keyboard", 85, 60, +0.06, 4000), ("Accessories", 170, 85, +0.03, 2000),
 ("Software", 62, 45, +0.02, 300), ("Training", 90, 35, 0.0, 1500),
]
def generate(seed):
    rng = np.random.default_rng(seed)
    rows = []
    n = 36
    season = 1 + 0.12*np.sin(np.arange(n)/12*2*np.pi - 1.2) + 0.05*(np.arange(n)%12 == 11)
    # a few portfolio-level regimes to create structure: a demand slump, a price push, a promo burst
    slump = np.ones(n); slump[14:19] *= 0.82                 # months 15-19: units down ~18%
    price_push = np.ones(n); price_push[24:] *= 1.06          # year 3: prices up 6%
    for name, p0, q0, trend, promo in PRODUCTS:
        phase = rng.uniform(0, 2*np.pi); amp = rng.uniform(0.05, 0.25)
        pv = rng.normal(0, 0.08, n); vv = rng.normal(0, 0.10, n)
        price = p0 * (1 + trend*np.arange(n)/12) * price_push * (1 + 0.03*np.sin(np.arange(n)/6*np.pi + phase)) * (1 + pv*0.3)
        units = q0 * season * slump * (1 + amp*np.sin(np.arange(n)/12*2*np.pi + phase)) * (1 + vv)
        # product-specific shocks: one product surges in year 3 (needle), one loses share (mix)
        if name == "Handset Standard": units[26:] *= 1.9
        if name == "Handset Compact": units[16:20] *= 0.78
        if name == "Slate 8": units[28:] *= 0.7
        # mix event, months 21-22: buyers trade down from Slate 8 (2100) to Slate 10 (850); total units ~flat
        if name == "Slate 8": units[20:22] *= 0.55
        if name == "Slate 10": units[20:22] += 0.45 * 550 * season[20:22] * slump[20:22]
        promo_s = promo * (1 + rng.normal(0, 0.35, n)).clip(0.2, 2.2) if promo else np.zeros(n)
        promo_s = np.round(promo_s / 1000) * 1000
        for t in range(n):
            fy = 24 + t//12; m = t % 12
            u = max(int(round(units[t])), 5); p = round(float(price[t]), 2)
            rows.append([f"FY{fy}", MO[m], name, u, p, int(promo_s[t]), round(u*p, 2)])
    df = pd.DataFrame(rows, columns=["Year","Month","Product","Volume","Selling Price","Promotion Spend","Revenue"])
    return df
if __name__ == "__main__":
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    df = generate(seed)
    os.makedirs(os.path.join(ROOT, "data/synthetic"), exist_ok=True)
    df.to_csv(os.path.join(ROOT, "data/synthetic/volume_analysis_synthetic.csv"), index=False)
    print(f"seed={seed} rows={len(df)} products={df.Product.nunique()} months={df.groupby(['Year','Month']).ngroups}")
