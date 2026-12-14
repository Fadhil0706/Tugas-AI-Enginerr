"""Perhitungan biaya dengan tarif FIKTIF. Perintah: python -m simulation.cost"""
from app.config import Pricing

P = Pricing()
IN_TOK, OUT_TOK = 1500, 500
c_in = IN_TOK * P.input_usd_per_million / 1e6
c_out = OUT_TOK * P.output_usd_per_million / 1e6
per_call = c_in + c_out

base_calls = 10_000
retry_calls = int(base_calls * 0.20)
base = base_calls * per_call
with_retry = (base_calls + retry_calls) * per_call

print(f"biaya input   : {IN_TOK} x {P.input_usd_per_million}/1e6  = USD {c_in:.5f}")
print(f"biaya output  : {OUT_TOK} x {P.output_usd_per_million}/1e6 = USD {c_out:.5f}")
print(f"total/panggilan: USD {per_call:.5f}")
print(f"{base_calls:,} panggilan            : USD {base:,.2f}")
print(f"{base_calls:,} + {retry_calls:,} retry ({base_calls + retry_calls:,}) : USD {with_retry:,.2f}")
print(f"selisih: USD {with_retry - base:,.2f} (+{(with_retry / base - 1) * 100:.0f}%)")
