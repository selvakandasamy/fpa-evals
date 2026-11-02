"""
bridge.py — deterministic price / volume / mix decomposition of a revenue variance.

Given base and comparison periods for a set of products (volume q, price p):
  volume effect = (Q1 - Q0) * P0avg              where Q = total units, P0avg = R0 / Q0
  mix effect    = sum_i (q1_i - Q1 * s0_i) * p0_i  where s0_i = q0_i / Q0 (base unit share)
  price effect  = sum_i (p1_i - p0_i) * q1_i
These sum EXACTLY to R1 - R0 (price effect taken at comparison volume, so no residual).
Net-after-promo adds: promo effect = -(promo1 - promo0).
"""
from dataclasses import dataclass
from typing import Dict, List


@dataclass
class Row:
    product: str
    q0: float; p0: float; promo0: float
    q1: float; p1: float; promo1: float

    @property
    def r0(self): return self.q0 * self.p0
    @property
    def r1(self): return self.q1 * self.p1


def revenue_bridge(rows: List[Row]) -> Dict:
    Q0 = sum(r.q0 for r in rows); Q1 = sum(r.q1 for r in rows)
    R0 = sum(r.r0 for r in rows); R1 = sum(r.r1 for r in rows)
    p0avg = R0 / Q0
    volume = (Q1 - Q0) * p0avg
    mix = sum((r.q1 - Q1 * (r.q0 / Q0)) * r.p0 for r in rows)
    price = sum((r.p1 - r.p0) * r.q1 for r in rows)
    total = R1 - R0
    assert abs(volume + mix + price - total) < 1e-6 * max(1.0, abs(total)), "bridge does not sum"
    by_product = sorted(((r.product, r.r1 - r.r0) for r in rows), key=lambda x: -abs(x[1]))
    gross = sum(abs(v) for _, v in by_product) or 1.0
    return {
        "R0": R0, "R1": R1, "total": total, "Q0": Q0, "Q1": Q1,
        "volume": volume, "mix": mix, "price": price,
        "by_product": [{"product": n, "delta": v, "share_of_gross": abs(v) / gross} for n, v in by_product],
    }


def net_bridge(rows: List[Row]) -> Dict:
    b = revenue_bridge(rows)
    promo0 = sum(r.promo0 for r in rows); promo1 = sum(r.promo1 for r in rows)
    b["promo"] = -(promo1 - promo0)
    b["net0"] = b["R0"] - promo0; b["net1"] = b["R1"] - promo1
    b["net_total"] = b["net1"] - b["net0"]
    assert abs(b["volume"] + b["mix"] + b["price"] + b["promo"] - b["net_total"]) < 1e-6 * max(1.0, abs(b["net_total"]))
    return b


# ---- self-tests -----------------------------------------------------------
if __name__ == "__main__":
    # 1. pure volume: same prices, same shares, units x2  -> all volume
    rows = [Row("A", 100, 10, 0, 200, 10, 0), Row("B", 100, 20, 0, 200, 20, 0)]
    b = revenue_bridge(rows); assert abs(b["volume"] - 3000) < 1e-9 and abs(b["mix"]) < 1e-9 and abs(b["price"]) < 1e-9
    # 2. pure price: same units, price +10% -> all price
    rows = [Row("A", 100, 10, 0, 100, 11, 0), Row("B", 100, 20, 0, 100, 22, 0)]
    b = revenue_bridge(rows); assert abs(b["price"] - 300) < 1e-9 and abs(b["volume"]) < 1e-9 and abs(b["mix"]) < 1e-9
    # 3. pure mix: same total units, same prices, shift to cheaper -> all mix, negative
    rows = [Row("A", 100, 10, 0, 150, 10, 0), Row("B", 100, 20, 0, 50, 20, 0)]
    b = revenue_bridge(rows); assert abs(b["volume"]) < 1e-9 and abs(b["price"]) < 1e-9 and abs(b["mix"] + 500) < 1e-9
    # 4. mixed case sums exactly
    rows = [Row("A", 120, 9.5, 500, 90, 11.0, 800), Row("B", 30, 25, 100, 70, 24, 50), Row("C", 5, 100, 0, 9, 90, 0)]
    b = net_bridge(rows); assert abs(b["volume"] + b["mix"] + b["price"] - b["total"]) < 1e-9
    print("bridge.py self-tests passed")
