# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Group assignment (3 people) for INF 528, Assignment #4: "LPG + Ontology + Inference = Knowledge Graph", then a GraphRAG (Text2Cypher) chatbot on top. Topic: **The Lord of the Rings, the Fellowship and Middle-earth**. The spec is `Assignment4.pdf`; it is gitignored and exists only locally. The approved plan (Turkish: summary, schema contract, schedule, roles) is `docs/plan.md`; the concept explanations are in `docs/learning-notes.md`.

- **Deadline:** Mon 7 Dec 2026, 23:59. **Presentation:** Tue 8 Dec 2026, 10 min.
- **Repo:** https://github.com/mirzakarlidag/INF_528_HW4 (public, branch `main`). Never commit LLM keys or Neo4j credentials; they live in `.env` (gitignored) or Colab Secrets.
- **Division of work (hybrid):** team member A writes the entity list and `cypher/01_lpg.cypher` by hand (the assignment requires hand-written CREATE statements: do not generate them). B writes inference rule R1 in `cypher/04_inference.cypher`. Claude writes the Python code and the other Cypher scripts, and explains them. The user and the team communicate in Turkish; code, README and report are in English, and `docs/learning-notes.md` is in Turkish.

## Commands

Run everything from the repo root with the venv (`python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`). Settings come from Colab secrets, then env vars, then `.env` (see `.env.example` and `settings.py`).

```bash
python -m scripts.run_cypher cypher/01_lpg.cypher                # run any .cypher file statement by statement
python -m ontology.build_ontology                                # write ontology/lotr.ttl (rdflib)
python -m ontology.load_ontology [--reset]                       # load it with rdflib-neo4j
python -m scripts.run_cypher cypher/02_instance_of.cypher cypher/03_domain_range_check.cypher cypher/04_inference.cypher
python -m chatbot.graphrag "Who is Gandalf?"                     # one question (no args = interactive)
python -m chatbot.graphrag --show-schema                         # schema text given to the LLM (no LLM needed)
python -m eval.run_eval --check                                  # gold + few-shot queries run? (no LLM needed)
python -m eval.run_eval --split dev [--model M] [--name N] [--no-catalog|--no-fewshot|--no-json|--think]
```

For local testing without Aura: `docker run -d --name inf528-neo4j -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/testpassword123 neo4j:latest`, then set `NEO4J_URI=bolt://localhost:7687`.

## Architecture

- **Graph pipeline (order matters):** `01_lpg` (LPG) → `ontology/load_ontology.py` → `02_instance_of` → `03_domain_range_check` → `04_inference` → re-run `03`. Writing `01_lpg` again wipes the LPG (it keeps the `:Resource` ontology nodes), so `02` and `04` must be re-run afterwards.
- **Name contract:** node labels and relationship types in the LPG must equal the class and property names in `ontology/build_ontology.py` (`CLASSES`, `PROPERTIES`). `02_instance_of` copies each ontology URI's local name into `name` and links nodes by label = class name.
- **rdflib-neo4j mapping (IGNORE strategy, verified):** resources become `:Resource {uri}`; `rdf:type` becomes a label (`:Class`, `:Property`); `rdfs:subClassOf/domain/range` become `:subClassOf/:domain/:range` relationships. The loader needs the unique constraint on `:Resource(uri)`.
- **Inference:** every inferred relationship carries `inferred: true` and `rule` (`R1` = COMPANION_OF from shared Group membership, stored once per pair with `a.name < b.name`, so query it without direction; `R2` = INSTANCE_OF to superclasses via `subClassOf*`). R2 puts any two characters two hops apart through the `Character` class node, so story path queries must exclude ontology nodes (`WHERE none(n IN nodes(p) WHERE n:Resource)`).
- **Chatbot (`chatbot/graphrag.py`):** the schema is introspected from the DB (`load_schema`), so the prompt follows graph changes automatically. Flow: Text2Cypher on a local Ollama model, with JSON output via `format` → `validate` (read-only, known labels and relationship types) + `EXPLAIN` → read transaction → retry with the error, up to `max_retries` → `decide_provenance` (in code: `inferred` flags returned by the query, inferred-only relationship types named in or returned by the query, class stats for INSTANCE_OF) → grounded answer, with a provenance sentence appended by code. Prompts live in `chatbot/prompts.py`; few-shot examples are in `chatbot/fewshot.yaml`.
- **Evaluation (`eval/run_eval.py`):** `eval/questions.yaml` has dev/test splits with gold Cypher. Tune on dev and report test. Few-shot questions must not duplicate eval questions (the script warns if they do). Results are written as CSVs in `eval/results/`. Problems found and their fixes go in `docs/failure-log.md` (report material).
- **Local LLM constraint:** the dev machine is a Mac mini M4 with 16 GB; only models of about 8–14B (Q4) fit. Candidates are `qwen3:8b`, `qwen2.5-coder:7b` and `tomasonjo/llama3-text2cypher-demo`. The deliverable chatbot must also run in Google Colab, using Ollama on a T4 runtime with the same model; AuraDB Free is the shared database for that reason.
