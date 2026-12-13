"""Check a 16x16 battle sprite text grid (one row per line) before it is adopted.

Usage: python3 tools/check_sprite.py path/to/sprite.txt
"""
import sys

ALLOWED = set(".#x:")


def check(rows):
    problems = []
    if len(rows) != 16:
        problems.append("expected 16 rows, got %d" % len(rows))
    for index, row in enumerate(rows, 1):
        if len(row) != 16:
            problems.append("row %d has %d characters" % (index, len(row)))
        bad = sorted(set(row) - ALLOWED)
        if bad:
            problems.append("row %d uses %s" % (index, "".join(bad)))
    if not any(ch in "#x" for row in rows for ch in row):
        problems.append("no ink at all")
    return problems


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as handle:
        lines = [line.rstrip("\n") for line in handle if line.strip()]
    issues = check(lines)
    print("OK" if not issues else "\n".join(issues))
    sys.exit(1 if issues else 0)
