"""GraphRAG chatbot: question -> local LLM (Text2Cypher) -> Neo4j -> local LLM (grounded answer).

Usage (from the repository root):
    python -m chatbot.graphrag "Who is Gandalf?"
    python -m chatbot.graphrag --model qwen2.5-coder:7b "Which characters carry an artifact?"
    python -m chatbot.graphrag                  # interactive mode
    python -m chatbot.graphrag --show-schema    # print what the LLM is told about the graph

Steps of one question (see GraphRAG.ask):
  1. text2cypher: the LLM gets the graph schema (+ entity names, + few-shot examples)
     and writes a Cypher query.
  2. validate + run: the query must be read-only and use only labels / relationship
     types that exist; it is syntax-checked with EXPLAIN and run in a read transaction.
     On an error or an empty result the problem is sent back to the LLM (max_retries).
  3. provenance: code (not the LLM) decides whether the result rests on explicit
     relationships, on relationships created by an inference rule, or on both.
  4. answer: the LLM phrases an answer using only the returned rows; the provenance
     sentence is appended by code.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import ollama
import yaml
from neo4j import Driver, Query, RoutingControl
from neo4j.exceptions import Neo4jError

from chatbot import prompts
from settings import get_setting, neo4j_database, neo4j_driver

FEWSHOT_PATH = Path(__file__).with_name("fewshot.yaml")
DEFAULT_MODEL = "qwen3:8b"

ONTOLOGY_LABELS = {"Resource", "Class", "Property"}  # nodes created by rdflib-neo4j
ONTOLOGY_RELS = {"INSTANCE_OF", "subClassOf"}
SYMMETRIC_TYPES = {"COMPANION_OF"}  # stored once per pair by rule R1: query without direction

CYPHER_JSON_SCHEMA = {
    "type": "object",
    "properties": {"cypher": {"type": "string"}},
    "required": ["cypher"],
}
QUOTED = re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"")
WRITE_CLAUSE = re.compile(r"\b(CREATE|MERGE|SET|DELETE|DETACH|REMOVE|DROP|FOREACH|LOAD\s+CSV)\b", re.IGNORECASE)
LABELS_IN_PATTERN = re.compile(r"\(\s*\w*\s*:\s*([A-Za-z_][\w|&!:]*)")
RELS_IN_PATTERN = re.compile(r"\[\s*\w*\s*:\s*([A-Za-z_][\w|:]*)")


# --------------------------------------------------------------------------- schema
@dataclass
class GraphSchema:
    """What the LLM is told about the graph, plus lookup sets used by validation/provenance."""

    text: str = ""
    labels: set[str] = field(default_factory=set)
    rel_types: set[str] = field(default_factory=set)
    inferred_only: set[str] = field(default_factory=set)  # every relationship of the type is inferred
    rules_by_type: dict[str, set[str]] = field(default_factory=dict)
    class_stats: dict[str, tuple[int, int]] = field(default_factory=dict)  # class -> (explicit, inferred)


def _type_name(value) -> str:
    if isinstance(value, bool):
        return "BOOLEAN"
    if isinstance(value, int):
        return "INTEGER"
    if isinstance(value, float):
        return "FLOAT"
    if isinstance(value, list):
        return "LIST"
    return "STRING"


def load_schema(driver: Driver, database: str, include_catalog: bool = True) -> GraphSchema:
    """Read the schema from the database itself, so the prompt always matches the graph."""

    def read(cypher: str) -> list[dict]:
        records, _, _ = driver.execute_query(cypher, database_=database, routing_=RoutingControl.READ)
        return [record.data() for record in records]

    nodes = read("MATCH (n) WHERE NOT n:Resource RETURN labels(n) AS labels, properties(n) AS props")
    rels = read(
        "MATCH (a)-[r]->(b) WHERE NOT a:Resource AND NOT b:Resource "
        "RETURN labels(a) AS src, type(r) AS type, labels(b) AS dst, properties(r) AS props"
    )
    hierarchy = read(  # class names exist once cypher/02_instance_of.cypher has run
        "MATCH (c:Class) WHERE c.name IS NOT NULL OPTIONAL MATCH (c)-[:subClassOf]->(p:Class) "
        "RETURN c.name AS cls, p.name AS parent ORDER BY cls"
    )
    instance_of = read(
        "MATCH (n)-[r:INSTANCE_OF]->(c:Class) WHERE NOT n:Resource "
        "RETURN c.name AS cls, count(*) AS total, "
        "sum(CASE WHEN r.inferred THEN 1 ELSE 0 END) AS inferred, collect(DISTINCT r.rule) AS rules"
    )

    props_by_label: dict[str, dict[str, str]] = defaultdict(dict)
    names_by_label: dict[str, list[tuple[str, list]]] = defaultdict(list)
    for row in nodes:
        for label in row["labels"]:
            for key, value in row["props"].items():
                props_by_label[label].setdefault(key, _type_name(value))
        if row["props"].get("name") and row["labels"]:
            names_by_label[row["labels"][0]].append((row["props"]["name"], row["props"].get("aliases") or []))

    patterns: dict[str, dict] = defaultdict(
        lambda: {"src": set(), "dst": set(), "count": 0, "inferred": 0, "props": set(), "rules": set()}
    )
    for row in rels:
        p = patterns[row["type"]]
        p["src"].update(row["src"])
        p["dst"].update(row["dst"])
        p["count"] += 1
        p["props"].update(row["props"])
        if row["props"].get("inferred"):
            p["inferred"] += 1
            if row["props"].get("rule"):
                p["rules"].add(row["props"]["rule"])

    lines = ["Node labels and their properties:"]
    for label in sorted(props_by_label):
        props = ", ".join(f"{key} ({kind})" for key, kind in sorted(props_by_label[label].items()))
        lines.append(f"- {label}: {props}")

    lines += ["", "Relationships (direction matters):"]
    for rel_type in sorted(patterns):
        p = patterns[rel_type]
        rel_props = " {" + ", ".join(sorted(p["props"])) + "}" if p["props"] else ""
        arrow = "-" if rel_type in SYMMETRIC_TYPES else "->"
        notes = []
        if p["inferred"] and p["inferred"] == p["count"]:
            notes.append("inferred by rule " + ", ".join(sorted(p["rules"])))
        elif p["inferred"]:
            notes.append("partly inferred")
        if rel_type in SYMMETRIC_TYPES:
            notes.append("symmetric: match it without direction")
        note = f"   # {'; '.join(notes)}" if notes else ""
        lines.append(
            f"- (:{'|'.join(sorted(p['src']))})-[:{rel_type}{rel_props}]{arrow}(:{'|'.join(sorted(p['dst']))}){note}"
        )

    if hierarchy:
        subclass_links = [f"{row['cls']} -> {row['parent']}" for row in hierarchy if row["parent"]]
        top_level = [row["cls"] for row in hierarchy if not row["parent"]]
        lines += [
            "",
            "Ontology layer (classes are nodes labelled Class, identified by their `name`):",
            "- (n)-[r:INSTANCE_OF]->(c:Class) links every node to its class; "
            "links to superclasses are inferred (r.inferred = true).",
            "- (c:Class)-[:subClassOf]->(parent:Class)",
            "- Top-level classes: " + ", ".join(top_level),
            "- Subclasses: " + "; ".join(subclass_links),
        ]

    if include_catalog:
        lines += ["", "Entities (use these exact names):"]
        for label in sorted(names_by_label):
            entries = [
                f"{name} (aka {', '.join(aliases)})" if aliases else name
                for name, aliases in sorted(names_by_label[label])
            ]
            lines.append(f"- {label}: " + "; ".join(entries))

    rules_by_type = {t: set(p["rules"]) for t, p in patterns.items()}
    rules_by_type["INSTANCE_OF"] = {rule for row in instance_of for rule in row["rules"] if rule}
    return GraphSchema(
        text="\n".join(lines),
        labels=set(props_by_label) | ONTOLOGY_LABELS,
        rel_types=set(patterns) | ONTOLOGY_RELS,
        inferred_only={t for t, p in patterns.items() if p["count"] and p["inferred"] == p["count"]},
        rules_by_type=rules_by_type,
        class_stats={row["cls"]: (row["total"] - row["inferred"], row["inferred"]) for row in instance_of},
    )


# ------------------------------------------------------------- query inspection
def _strip_strings(cypher: str) -> str:
    return QUOTED.sub("''", cypher)


def relationship_types(cypher: str) -> set[str]:
    bare = _strip_strings(cypher)
    return {t for group in RELS_IN_PATTERN.findall(bare) for t in re.split(r"[|:]", group) if t}


def node_labels(cypher: str) -> set[str]:
    bare = _strip_strings(cypher)
    return {t for group in LABELS_IN_PATTERN.findall(bare) for t in re.split(r"[|&!:]", group) if t}


def validate(cypher: str, schema: GraphSchema) -> str | None:
    """Return a description of the problem, or None if the query looks acceptable."""
    if not cypher:
        return "The reply did not contain a Cypher query."
    write = WRITE_CLAUSE.search(_strip_strings(cypher))
    if write:
        return f"The query uses {write.group(1).upper()}, but only read-only queries are allowed."
    unknown_labels = node_labels(cypher) - schema.labels
    if unknown_labels:
        return (
            f"Unknown label(s): {', '.join(sorted(unknown_labels))}. Graph labels are: "
            f"{', '.join(sorted(schema.labels - ONTOLOGY_LABELS))}. For kinds of things such as "
            "Character, use (n)-[:INSTANCE_OF]->(:Class {name: '...'})."
        )
    unknown_rels = relationship_types(cypher) - schema.rel_types
    if unknown_rels:
        return (
            f"Unknown relationship type(s): {', '.join(sorted(unknown_rels))}. "
            f"Available: {', '.join(sorted(schema.rel_types))}."
        )
    return None


def _inferred_flags(value, key: str = ""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _inferred_flags(v, k)
    elif isinstance(value, list):
        for item in value:
            yield from _inferred_flags(item, key)
    elif isinstance(value, bool) and "inferred" in key.lower():
        yield value


def _strings(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)
    elif isinstance(value, str):
        yield value


def decide_provenance(cypher: str, rows: list[dict] | None, schema: GraphSchema) -> tuple[str, set[str]]:
    """Decide in code whether the answer rests on explicit facts, inferred ones, or both.

    Evidence used, strongest first: the `inferred` flags the query returned; relationship
    types whose relationships are all inferred (e.g. COMPANION_OF); and, for INSTANCE_OF,
    the classes named in the query (links to superclasses are inferred by rule R2).
    Relationship types count as used when the query names them or returns them as values
    (type(r) or a path's relationship list), so patterns like [*..6] are covered too.
    """
    if rows is None:
        return "error", set()
    if not rows:
        return "none", set()

    returned = {s for row in rows for s in _strings(row)} & (schema.rel_types | ONTOLOGY_RELS)
    used = relationship_types(cypher) | returned
    sources: set[str] = set()
    flags = [flag for row in rows for flag in _inferred_flags(row)]
    if flags:
        sources.update("inferred" if flag else "explicit" for flag in flags)
        if used & schema.inferred_only:
            sources.add("inferred")
    else:
        for rel_type in used - ONTOLOGY_RELS:
            sources.add("inferred" if rel_type in schema.inferred_only else "explicit")
        if "INSTANCE_OF" in used:
            named = {m.strip("'\"") for m in QUOTED.findall(cypher)} & set(schema.class_stats)
            if not named:
                sources.update({"explicit", "inferred"})
            for cls in named:
                explicit, inferred = schema.class_stats[cls]
                if explicit:
                    sources.add("explicit")
                if inferred:
                    sources.add("inferred")
    if not sources:
        sources.add("explicit")  # only node properties were used

    label = "mixed" if len(sources) > 1 else sources.pop()
    rules = set()
    if label != "explicit":
        for rel_type in used:
            rules |= schema.rules_by_type.get(rel_type, set())
    return label, rules


def provenance_sentence(label: str, rules: set[str]) -> str:
    described = [prompts.RULE_DESCRIPTIONS.get(rule, rule) for rule in sorted(rules)]
    if not described:
        text = "inference rules"
    elif len(described) == 1:
        text = "inference rule " + described[0]
    else:
        text = "inference rules " + " and ".join(described)
    return prompts.PROVENANCE_SENTENCES[label].replace("<<RULES>>", text)


def extract_cypher(reply: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", reply, flags=re.DOTALL).strip()
    try:
        data = json.loads(text)
        if isinstance(data, dict) and isinstance(data.get("cypher"), str):
            text = data["cypher"]
    except json.JSONDecodeError:
        block = re.search(r"```(?:cypher)?\s*(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
        if block:
            text = block.group(1)
    return text.strip().rstrip(";").strip()


def load_fewshot(path: Path = FEWSHOT_PATH) -> list[dict]:
    if not path.exists():
        return []
    return yaml.safe_load(path.read_text(encoding="utf-8")) or []


# --------------------------------------------------------------------- pipeline
@dataclass
class PipelineConfig:
    model: str = field(default_factory=lambda: get_setting("LLM_MODEL", DEFAULT_MODEL) or DEFAULT_MODEL)
    use_catalog: bool = True  # list every entity name (and alias) in the prompt
    use_fewshot: bool = True  # show the examples from chatbot/fewshot.yaml
    use_json_format: bool = True  # constrain the reply to {"cypher": "..."} with Ollama's `format`
    max_retries: int = 2  # how often an error / empty result is sent back to the LLM
    think: bool = False  # reasoning mode for models that support it (e.g. qwen3)
    temperature: float = 0.0
    num_ctx: int = 8192


@dataclass
class Attempt:
    cypher: str
    problem: str | None
    rows: int | None
    seconds: float


@dataclass
class ChatResult:
    question: str
    cypher: str
    rows: list[dict] | None
    provenance: str
    rules: set[str]
    answer: str
    attempts: list[Attempt]
    seconds: float


class GraphRAG:
    def __init__(self, config: PipelineConfig | None = None, driver: Driver | None = None):
        self.config = config or PipelineConfig()
        self.driver = driver or neo4j_driver()
        self.database = neo4j_database()
        self.llm = ollama.Client(host=get_setting("OLLAMA_HOST", "http://localhost:11434"))
        try:
            capabilities = getattr(self.llm.show(self.config.model), "capabilities", None) or []
        except ollama.ResponseError as error:
            raise RuntimeError(
                f"Ollama has no model {self.config.model!r} ({error}). Run: ollama pull {self.config.model}"
            ) from error
        self.supports_thinking = "thinking" in capabilities
        self.schema = load_schema(self.driver, self.database, include_catalog=self.config.use_catalog)
        self.fewshot = load_fewshot() if self.config.use_fewshot else []

    # ---- LLM calls
    def _chat(self, messages: list[dict], json_format: bool, think: bool | None) -> str:
        kwargs = {
            "model": self.config.model,
            "messages": messages,
            "options": {"temperature": self.config.temperature, "num_ctx": self.config.num_ctx},
        }
        if json_format:
            kwargs["format"] = CYPHER_JSON_SCHEMA
        if self.supports_thinking and think is not None:
            kwargs["think"] = think
        return self.llm.chat(**kwargs).message.content or ""

    def text2cypher_messages(self, question: str) -> list[dict]:
        use_json = self.config.use_json_format
        system = prompts.TEXT2CYPHER_SYSTEM.replace("<<SCHEMA>>", self.schema.text).replace(
            "<<OUTPUT>>", prompts.OUTPUT_JSON if use_json else prompts.OUTPUT_CODEBLOCK
        )
        messages = [{"role": "system", "content": system}]
        for example in self.fewshot:
            reply = (
                json.dumps({"cypher": example["cypher"]}, ensure_ascii=False)
                if use_json
                else f"```cypher\n{example['cypher']}\n```"
            )
            messages += [
                {"role": "user", "content": example["question"]},
                {"role": "assistant", "content": reply},
            ]
        messages.append({"role": "user", "content": question})
        return messages

    # ---- database
    def run_query(self, cypher: str) -> list[dict]:
        records, _, _ = self.driver.execute_query(
            Query(cypher, timeout=20), database_=self.database, routing_=RoutingControl.READ
        )
        return [record.data() for record in records]

    def _check_and_run(self, cypher: str) -> tuple[str | None, list[dict] | None]:
        problem = validate(cypher, self.schema)
        if problem:
            return problem, None
        try:
            self.driver.execute_query("EXPLAIN " + cypher, database_=self.database, routing_=RoutingControl.READ)
            return None, self.run_query(cypher)
        except Neo4jError as error:
            return f"Neo4j rejected the query: {error.message}", None

    # ---- steps
    def text2cypher(self, question: str) -> tuple[str, list[dict] | None, list[Attempt]]:
        messages = self.text2cypher_messages(question)
        attempts: list[Attempt] = []
        cypher, rows = "", None
        for number in range(self.config.max_retries + 1):
            started = time.perf_counter()
            reply = self._chat(messages, json_format=self.config.use_json_format, think=self.config.think)
            cypher = extract_cypher(reply)
            problem, rows = self._check_and_run(cypher)
            attempts.append(Attempt(cypher, problem, None if rows is None else len(rows), time.perf_counter() - started))
            if problem is None and rows:
                break
            if number == self.config.max_retries:
                break
            if problem is None:  # it ran, but returned nothing
                if len(attempts) > 1 and attempts[-2].cypher == cypher:
                    break  # the LLM insists: accept that the graph has no answer
                problem = (
                    "The query ran but returned no rows. Check the exact entity names, the relationship "
                    "types and their directions. If the graph really has no answer, repeat the same query."
                )
            messages += [
                {"role": "assistant", "content": reply},
                {
                    "role": "user",
                    "content": prompts.FIX_USER.replace("<<PROBLEM>>", problem).replace("<<QUESTION>>", question),
                },
            ]
        return cypher, rows, attempts

    def answer(self, question: str, rows: list[dict] | None) -> str:
        if rows is None:
            return "Sorry, I could not turn this question into a valid query on the knowledge graph."
        results = json.dumps(rows[:50], ensure_ascii=False, default=str)
        messages = [
            {"role": "system", "content": prompts.ANSWER_SYSTEM},
            {
                "role": "user",
                "content": prompts.ANSWER_USER.replace("<<QUESTION>>", question).replace("<<RESULTS>>", results),
            },
        ]
        reply = self._chat(messages, json_format=False, think=False)
        return re.sub(r"<think>.*?</think>", "", reply, flags=re.DOTALL).strip()

    def ask(self, question: str, generate_answer: bool = True) -> ChatResult:
        started = time.perf_counter()
        cypher, rows, attempts = self.text2cypher(question)
        provenance, rules = decide_provenance(cypher, rows, self.schema)
        answer = ""
        if generate_answer:
            answer = f"{self.answer(question, rows)}\n\n{provenance_sentence(provenance, rules)}"
        return ChatResult(question, cypher, rows, provenance, rules, answer, attempts, time.perf_counter() - started)

    def close(self) -> None:
        self.driver.close()


# -------------------------------------------------------------------------- CLI
def print_result(result: ChatResult) -> None:
    for number, attempt in enumerate(result.attempts, start=1):
        status = attempt.problem or f"{attempt.rows} row(s)"
        print(f"\n[attempt {number}, {attempt.seconds:.1f}s] {status}\n{attempt.cypher}")
    rows = result.rows or []
    print(f"\nRaw result ({len(rows)} rows):")
    for row in rows[:10]:
        print("  ", json.dumps(row, ensure_ascii=False, default=str))
    print(f"\nProvenance: {result.provenance} {sorted(result.rules) or ''}")
    print(f"\nAnswer ({result.seconds:.1f}s total):\n{result.answer}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="GraphRAG chatbot over the LOTR knowledge graph.")
    parser.add_argument("question", nargs="*", help="question to ask (omit for interactive mode)")
    parser.add_argument("--model", help="Ollama model (default: LLM_MODEL or qwen3:8b)")
    parser.add_argument("--think", action="store_true", help="enable reasoning mode if the model supports it")
    parser.add_argument("--no-catalog", action="store_true", help="do not list entity names in the prompt")
    parser.add_argument("--no-fewshot", action="store_true", help="do not show few-shot examples")
    parser.add_argument("--no-json", action="store_true", help="ask for a code block instead of JSON output")
    parser.add_argument("--retries", type=int, default=2, help="max corrections after an error or empty result")
    parser.add_argument("--show-schema", action="store_true", help="print the schema text given to the LLM")
    args = parser.parse_args()

    if args.show_schema:  # needs only the database, not the LLM
        driver = neo4j_driver()
        try:
            print(load_schema(driver, neo4j_database(), include_catalog=not args.no_catalog).text)
        finally:
            driver.close()
        return

    config = PipelineConfig(
        use_catalog=not args.no_catalog,
        use_fewshot=not args.no_fewshot,
        use_json_format=not args.no_json,
        max_retries=args.retries,
        think=args.think,
    )
    if args.model:
        config.model = args.model
    rag = GraphRAG(config)
    try:
        if args.question:
            print_result(rag.ask(" ".join(args.question)))
            return
        print(f"Model: {config.model}. Ask a question (empty line to quit).")
        while question := input("\n> ").strip():
            print_result(rag.ask(question))
    finally:
        rag.close()


if __name__ == "__main__":
    main()
