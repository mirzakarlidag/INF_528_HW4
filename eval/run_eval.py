"""Evaluate the chatbot's Text2Cypher step against questions with gold Cypher queries.

Usage (from the repository root):
    python -m eval.run_eval --check                        # only run the gold and few-shot queries
    python -m eval.run_eval --split dev                    # model from LLM_MODEL (default qwen3:8b)
    python -m eval.run_eval --split test --model qwen2.5-coder:7b --name coder7b
    python -m eval.run_eval --split dev --no-catalog --name no_catalog    # an ablation
    python -m eval.run_eval --split test --answers         # also generate the final answers

Each run writes eval/results/<date-time>_<name>_<split>.csv and prints a summary per type.

Metrics per question:
  ran         the generated query executed without error
  exact       same rows as the gold result: equal row count, and every gold row's values are
              found inside a different generated row (extra columns allowed; column names,
              column order and `inferred` flags ignored)
  recall      share of the gold values that also appear in the generated result
  prov_ok     the provenance decided by the code equals the expected one
  attempts    LLM calls needed (1 = right first time; more = corrected after an error/empty result)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path

import pandas as pd
import yaml
from neo4j import RoutingControl
from neo4j.exceptions import Neo4jError

from chatbot.graphrag import FEWSHOT_PATH, GraphRAG, PipelineConfig, load_fewshot
from settings import neo4j_database, neo4j_driver

QUESTIONS_PATH = Path(__file__).with_name("questions.yaml")
RESULTS_DIR = Path(__file__).with_name("results")
REQUIRED_KEYS = {"id", "split", "type", "provenance", "question", "gold_cypher"}


def load_questions(path: Path = QUESTIONS_PATH) -> list[dict]:
    questions = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    for q in questions:
        missing = REQUIRED_KEYS - q.keys()
        if missing:
            raise ValueError(f"{q.get('id', '?')}: missing keys {sorted(missing)}")
    ids = [q["id"] for q in questions]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ValueError(f"duplicate ids: {sorted(duplicates)}")
    return questions


def _normalise(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def warn_about_leakage(questions: list[dict]) -> None:
    fewshot = {_normalise(e["question"]) for e in load_fewshot(FEWSHOT_PATH)}
    for q in questions:
        if _normalise(q["question"]) in fewshot:
            print(f"WARNING: {q['id']} is also a few-shot example; its score is not meaningful.")


def _flatten(value, key: str = ""):
    if "inferred" in key.lower():
        return
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _flatten(v, k)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _flatten(item, key)
    elif value is None:
        return
    elif isinstance(value, float) and value.is_integer():
        yield str(int(value))
    else:
        yield str(value).strip().lower()


def compare(gold_rows: list[dict], rows: list[dict] | None) -> tuple[bool, float]:
    """Return (exact, recall) for a generated result against the gold result.

    exact: same number of rows, and every gold row is found inside a different generated
    row. Extra columns are allowed, because the gold query's choice of columns is arbitrary
    (returning a character's race as well as its name is not an error).
    """
    if rows is None:
        return False, 0.0
    gold_sets = sorted((set(_flatten(r)) for r in gold_rows), key=len, reverse=True)
    unused = [set(_flatten(r)) for r in rows]
    exact = len(gold_sets) == len(unused)
    for gold in gold_sets:
        match = next((row for row in unused if gold <= row), None)
        if match is None:
            exact = False
            break
        unused.remove(match)
    gold_values = {v for r in gold_rows for v in _flatten(r)}
    values = {v for r in rows for v in _flatten(r)}
    recall = len(gold_values & values) / len(gold_values) if gold_values else float(not values)
    return exact, recall


def check(questions: list[dict]) -> None:
    """Run every gold query and few-shot query (no LLM needed); report errors and empty results."""
    items = [(q["id"], q["gold_cypher"]) for q in questions]
    items += [(f"fewshot{i}", e["cypher"]) for i, e in enumerate(load_fewshot(FEWSHOT_PATH), start=1)]
    driver = neo4j_driver()
    try:
        for name, cypher in items:
            try:
                records, _, _ = driver.execute_query(cypher, database_=neo4j_database(), routing_=RoutingControl.READ)
                status = f"{len(records)} row(s)" if records else "EMPTY: check names/directions"
            except Neo4jError as error:
                status = f"ERROR: {error.message}"
            print(f"{name:10} {status}")
    finally:
        driver.close()


def evaluate(rag: GraphRAG, questions: list[dict], answers: bool = False) -> pd.DataFrame:
    records = []
    for q in questions:
        gold_rows = rag.run_query(q["gold_cypher"])
        result = rag.ask(q["question"], generate_answer=answers)
        exact, recall = compare(gold_rows, result.rows)
        last = result.attempts[-1]
        records.append(
            {
                "id": q["id"],
                "split": q["split"],
                "type": q["type"],
                "question": q["question"],
                "expected_provenance": q["provenance"],
                "provenance": result.provenance,
                "prov_ok": result.provenance == q["provenance"],
                "ran": result.rows is not None,
                "exact": exact,
                "recall": round(recall, 2),
                "attempts": len(result.attempts),
                "seconds": round(result.seconds, 1),
                "cypher": result.cypher,
                "problem": last.problem or "",
                "n_rows": len(result.rows) if result.rows is not None else None,
                "n_gold_rows": len(gold_rows),
                "result": json.dumps(result.rows, default=str, ensure_ascii=False)[:2000],
                "answer": result.answer,
            }
        )
        mark = "OK " if exact else ("~  " if recall == 1 else "X  ")
        print(f"{mark}{q['id']:6} {q['type']:12} recall={recall:.2f} prov={result.provenance:8} "
              f"tries={len(result.attempts)} {result.seconds:5.1f}s  {q['question']}")
    return pd.DataFrame.from_records(records)


def summarise(df: pd.DataFrame) -> pd.DataFrame:
    def stats(group: pd.DataFrame) -> dict:
        return {"n": len(group), **{c: float(group[c].mean()) for c in
                                    ("ran", "exact", "recall", "prov_ok", "attempts", "seconds")}}

    table = {question_type: stats(group) for question_type, group in df.groupby("type")}
    table["ALL"] = stats(df)
    return pd.DataFrame(table).T.round(2)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    parser.add_argument("--model", help="Ollama model (default: LLM_MODEL or qwen3:8b)")
    parser.add_argument("--name", help="label for this run in the results file name")
    parser.add_argument("--check", action="store_true", help="only run the gold and few-shot queries")
    parser.add_argument("--answers", action="store_true", help="also generate natural-language answers")
    parser.add_argument("--think", action="store_true")
    parser.add_argument("--no-catalog", action="store_true")
    parser.add_argument("--no-fewshot", action="store_true")
    parser.add_argument("--no-json", action="store_true")
    parser.add_argument("--retries", type=int, default=2)
    args = parser.parse_args()

    config = PipelineConfig(
        use_catalog=not args.no_catalog,
        use_fewshot=not args.no_fewshot,
        use_json_format=not args.no_json,
        max_retries=args.retries,
        think=args.think,
    )
    if args.model:
        config.model = args.model

    questions = load_questions()
    if args.check:
        check(questions)  # all splits
        return
    if args.split != "all":
        questions = [q for q in questions if q["split"] == args.split]
    rag = GraphRAG(config)
    try:
        warn_about_leakage(questions)
        print(f"Model {config.model} | {len(questions)} {args.split} question(s)\n")
        df = evaluate(rag, questions, answers=args.answers)
    finally:
        rag.close()

    RESULTS_DIR.mkdir(exist_ok=True)
    name = args.name or config.model.replace(":", "-").replace("/", "-")
    path = RESULTS_DIR / f"{dt.datetime.now():%Y%m%d-%H%M}_{name}_{args.split}.csv"
    df.to_csv(path, index=False)
    print("\n" + summarise(df).to_string())
    print(f"\nSaved {path}")


if __name__ == "__main__":
    main()
