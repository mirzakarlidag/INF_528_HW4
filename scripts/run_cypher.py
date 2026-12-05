"""Run one or more .cypher files against Neo4j, statement by statement.

Usage (from the repository root):
    python -m scripts.run_cypher cypher/01_lpg.cypher
    python -m scripts.run_cypher cypher/02_instance_of.cypher cypher/03_domain_range_check.cypher

For each statement it prints what changed (nodes/relationships created, ...) and,
for read queries, the returned rows. End every statement with `;` at the end of a line.
"""
from __future__ import annotations

import sys
from pathlib import Path

from settings import neo4j_database, neo4j_driver, split_cypher


def run_file(driver, database: str, path: Path) -> None:
    print(f"\n=== {path}")
    statements = split_cypher(path.read_text(encoding="utf-8"))
    with driver.session(database=database) as session:
        for number, statement in enumerate(statements, start=1):
            first_line = statement.splitlines()[0][:90]
            result = session.run(statement)
            rows = result.data()
            counters = result.consume().counters
            changes = {
                name: value
                for name, value in vars(counters).items()
                if isinstance(value, int) and not isinstance(value, bool) and value
            }
            print(f"[{number}] {first_line}")
            if changes:
                print("     changes:", changes)
            for row in rows[:25]:
                print("     ", row)
            if len(rows) > 25:
                print(f"      ... {len(rows) - 25} more rows")
            if not rows and not changes:
                print("      (no rows, no changes)")


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    driver = neo4j_driver()
    try:
        for name in sys.argv[1:]:
            run_file(driver, neo4j_database(), Path(name))
    finally:
        driver.close()


if __name__ == "__main__":
    main()
