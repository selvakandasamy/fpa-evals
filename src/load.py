import pandas as pd, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MO = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
DATASET = os.environ.get("DATASET", "synthetic")
RAW = {"synthetic": os.path.join(ROOT, "data/synthetic/volume_analysis_synthetic.csv"),
       "real": os.path.join(ROOT, "data/raw/volume_analysis.csv")}[DATASET]   # "real" = your own export, same 7 columns; never committed
OUT = os.path.join(ROOT, "out", DATASET); os.makedirs(OUT, exist_ok=True)

def load_env():
    """API keys from ROOT/.env. Variables already set in the environment always win. A missing file is fine."""
    f = os.path.join(ROOT, ".env")
    if not os.path.exists(f): return
    for line in open(f):
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1); os.environ.setdefault(k.strip(), v.strip().strip('"\''))

def load(clean_window=True) -> pd.DataFrame:
    raw = pd.read_csv(RAW, header=0)
    df = raw.iloc[:, :7].copy()
    df.columns = ["Year","Month","Product","Volume","Price","Promo","Revenue"]
    for c in ["Volume","Price","Promo","Revenue"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["fy"] = df.Year.str[2:].astype(int)
    df["m"] = df.Month.map({m: i+1 for i, m in enumerate(MO)})
    df["t"] = df.fy*12 + df.m - 1                 # month index
    df["q"] = (df.m-1)//3 + 1
    df["period"] = df.Year + " " + df.Month
    df["quarter"] = df.Year + " Q" + df.q.astype(str)
    # clean_window is kept for API compatibility; the synthetic set has no placeholder period to exclude.
    return df.dropna(subset=["Price"]).reset_index(drop=True)
