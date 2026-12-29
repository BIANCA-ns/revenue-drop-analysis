"""Run the SQL model and write a self-contained HTML dashboard with the results embedded."""
import json
from db import ROOT, connect, run

con = connect()
SOURCES = {"monthly": "monthly_kpis", "channel": "channel_decomposition", "channel_category": "channel_category",
           "shopping": "shopping_daily", "benchmark": "industry_benchmark"}
data = {}
for key, name in SOURCES.items():
    df = run(con, name)
    for c in df.select_dtypes("datetime").columns:
        df[c] = df[c].dt.strftime("%Y-%m-%d")
    data[key] = json.loads(df.round(4).to_json(orient="records"))

html = (ROOT / "src" / "template.html").read_text().replace("__DATA__", json.dumps(data, separators=(",", ":")))
(ROOT.parent / "web/index.html").write_text(html)
print(f"../web/index.html written, {len(html) / 1024:.0f} KB")
