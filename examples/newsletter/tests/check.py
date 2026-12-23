"""Offline demo. Run from examples/newsletter with Python 3 and Node.js."""

import json
import sqlite3
import subprocess
from pathlib import Path

rows = json.loads(subprocess.check_output(["node", "tests/demo.cjs"], text=True))
db = sqlite3.connect(":memory:")
db.execute("ATTACH DATABASE ':memory:' AS sgtm_demo")


def sql(n):
    return next(Path("sql").glob(n + "-*.sql")).read_text()


def run(q):
    return db.execute(q).fetchall()


def check(actual, expected):
    if actual != expected:
        raise AssertionError((actual, expected))


db.executescript(sql("00"))
db.executescript(sql("01").replace("CREATE OR REPLACE VIEW", "CREATE VIEW"))
for table, observations in rows.items():
    for row in observations:
        db.execute(
            f"INSERT INTO sgtm_demo.{table} ({','.join(row)}) VALUES ({','.join('?' for _ in row)})",
            list(row.values()),
        )
check(run(sql("03")), [("A", 1, 1), ("B", 1, 0), ("C", 1, 2)])


# Only the time boundary conversion is mocked. All deduplication runs in SQL.
def alerts(lo, hi):
    query = (
        sql("02")
        .replace("UNIX_MILLIS(TIMESTAMP_SUB(@run_time, INTERVAL 1 HOUR))", str(lo))
        .replace("UNIX_MILLIS(@run_time)", str(hi))
    )
    return sorted(run(query))


def compare(lo, hi):
    query = (
        sql("04")
        .replace("UNIX_MILLIS(TIMESTAMP_SUB(@run_time, INTERVAL 3 HOUR))", str(lo))
        .replace("UNIX_MILLIS(TIMESTAMP_SUB(@run_time, INTERVAL 1 HOUR))", str(hi))
    )
    return sorted(run(query))


silver = "SELECT * FROM sgtm_demo.silver ORDER BY event_id"
gold = "SELECT * FROM sgtm_demo.gold"
check(run(silver), [("A", 100, "weekly", 1), ("C", 200, "weekly", 2)])
check(run(gold), [("weekly", 2)])
check(alerts(0, 500), [("BAD_ID", 1), ("DUPLICATE", 1)])
check(alerts(300, 400), [("DUPLICATE", 1)])
check(alerts(500, 1000), [])

# The site's own record. B never reaches the server, C reaches it twice.
db.executemany(
    "INSERT INTO sgtm_demo.web_signups VALUES (?,?)",
    [(90, "A"), (150, "B"), (190, "C")],
)
check(compare(0, 500), [("B", 1, 0), ("C", 1, 2)])
# B alone and C alone each return a row. The check on server data misses B.
check(compare(140, 160), [("B", 1, 0)])
check(alerts(140, 160), [])
# The repeat is found by its own arrival time, counted over the whole history.
check(compare(300, 310), [("C", 1, 2)])
# A arrives after the site recorded it, outside the window, and is not lost.
check(compare(90, 100), [])
check(compare(500, 1000), [])
print("Compared:", compare(0, 500))
print("Web / server:", run(sql("03")))
print("Silver:", run(silver), "Gold:", run(gold), "Alerts:", alerts(0, 500))
db.execute(
    "INSERT INTO sgtm_demo.bronze VALUES (150,'newsletter_signup','C','monthly','v1')"
)
check(run("SELECT * FROM sgtm_demo.conflicts"), [("C", 3, 2)])
check(run(gold), [("weekly", 1)])
check(alerts(0, 500), [("BAD_ID", 1), ("CONFLICT", 1)])
print(
    "After conflicting C:",
    run(gold),
    "Conflicts:",
    run("SELECT * FROM sgtm_demo.conflicts"),
)
print("PASS: offline JS mocks and SQLite.")
