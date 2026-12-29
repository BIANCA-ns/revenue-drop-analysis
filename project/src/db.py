"""Build the DuckDB model from the CSVs and run the named queries stored in /sql."""
from pathlib import Path
import re
import duckdb

ROOT = Path(__file__).resolve().parents[1]


def connect():
    con = duckdb.connect()
    sql = (ROOT / "sql" / "01_staging.sql").read_text()
    sql = sql.replace("{raw}", str(ROOT / "data" / "raw")).replace("{public}", str(ROOT / "data" / "public"))
    con.execute(sql)
    return con


def queries():
    found = {}
    for path in sorted((ROOT / "sql").glob("*.sql"))[1:]:
        for block in re.split(r"^-- name: ", path.read_text(), flags=re.M)[1:]:
            name, body = block.split("\n", 1)
            found[name.strip()] = body.strip()
    return found


def run(con, name):
    return con.execute(queries()[name]).df()
