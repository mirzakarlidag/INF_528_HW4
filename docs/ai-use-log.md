# AI-Use Log

Running notes for the AI-use note in the report: what each tool did and how we checked it.
The local LLMs that the chatbot runs on (Ollama) are part of the system, not authoring help,
so they are described in the report body instead.

| Date | Who | Tool | What it did | How we checked it |
|---|---|---|---|---|
| 2026-12-05 | team | Claude Code (Claude Opus 5.5) | Summarised the assignment and drafted the project plan (stack, schema contract, schedule) | Plan reviewed and approved by the team |
| 2026-12-05 | team | Claude Code (Claude Opus 5.5) | Wrote the repository skeleton and the Python code: ontology builder and loader, INSTANCE_OF / domain-range / R2 Cypher, GraphRAG pipeline, evaluation script | Loader, INSTANCE_OF, domain/range check (incl. a planted violation) and R2 run on a local Neo4j test graph; 22 offline checks of the validation/provenance logic. Each part still to be explained back by its owner |
| 2026-12-05 | team | Claude Code (Claude Opus 5.5) | Ran the chatbot end to end with `qwen3:8b` on the test graph; fixed the prompts, the provenance code and the evaluation metric (see `docs/failure-log.md`) | Six example questions, one per type, answered correctly on the first attempt after the fixes; 34 offline checks pass |
