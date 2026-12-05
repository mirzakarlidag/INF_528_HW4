# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

This is a group assignment for INF 528, Assignment #4: Knowledge Graph Construction and GraphRAG Chatbot Simulation. The full spec is in `Assignment4.pdf`, which is gitignored and exists only locally, so a fresh clone won't have it. The sections below summarize it. There is no code yet, and the group has not picked a topic yet. Update this file with real commands and the chosen topic once they exist.

**Repo:** https://github.com/mirzakarlidag/INF_528_HW4 (remote `origin`, branch `main`). The repo is **public**. Never commit LLM API keys or Neo4j credentials (URI, user, password): read them from environment variables or Colab secrets. `.env` is gitignored.

**Deadline:** Monday, 7 December 2026, 23:59. **Presentation:** Tuesday, 8 December 2026 (10 min).

## Pipeline to build (each stage builds on the previous one)

1. **LPG (Labeled Property Graph):** Neo4j graph built from hand-written Cypher `CREATE` statements, based on about 5 pages of source text on the chosen topic. It needs at least 15 nodes and at least 20 relationships, with meaningful labels and properties. Downloaded or ready-made graphs are not allowed. Add no ontology or classes at this stage.
2. **Ontology + inference (LPG → KG):**
   - Write an RDFS ontology in Turtle (`.ttl`), generated with Python `rdflib`. It needs 2–3 `rdfs:Class`, at least one `rdfs:subClassOf`, and `rdfs:domain`/`rdfs:range` on at least 3 relationship types.
   - Load the ontology into Neo4j with **rdflib-neo4j** (required). n10s is an option only on self-hosted Neo4j, because it does not work on Aura.
   - Link every graph node to its ontology class node with `INSTANCE_OF`. **Class and property names in the ontology must exactly match the node labels and relationship types in the graph**, so the two can be joined.
   - Write a Cypher query that checks the graph's relationships against the declared domain and range, and report any violations.
   - Write at least one Cypher inference rule that creates at least 3 new relationships, each marked `inferred: true`. Inferred and explicit relationships must stay distinguishable by this property, because the chatbot depends on it.
3. **GraphRAG chatbot (Google Colab / Python):** user question → LLM (Text2Cypher, with the graph schema in the prompt) → Neo4j → LLM (grounded answer). Every answer must say whether it came from an explicit or an inferred relationship (check the `inferred` property). Test it with at least 5 question types (entity info, relationship, path-finding, listing, comparison), including at least one explicit case and at least one inferred case.

## Deliverables

- A GitHub repo with a short README on how to run the code
- A Cypher export file holding every `CREATE` statement (LPG + `INSTANCE_OF` links + inference)
- The `.ttl` ontology file and the code that loads it into Neo4j
- The chatbot notebook or `.py` file. **It must not contain API keys:** read them from environment variables or Colab secrets.
- A 3–4 page PDF report, plus an appendix: entity/relationship list, graph schema, full TTL, the prompts used, and a full test table with the generated Cypher, raw result and final answer. Add an AI-use note.
- The presentation (PPTX/PDF), showing the LPG → KG before/after comparison and 2–3 chatbot Q&A examples
