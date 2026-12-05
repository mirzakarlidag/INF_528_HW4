# INF 528 – Assignment 4: Lord of the Rings Knowledge Graph and a Local-LLM GraphRAG Chatbot

We build a knowledge graph about *The Fellowship of the Ring* following the formula
**Labeled Property Graph (LPG) + Ontology + Inference = Knowledge Graph**. On top of it we build a
GraphRAG (Text2Cypher) chatbot that runs on a **local open-weight LLM served by Ollama**:

```
question → local LLM writes Cypher → Neo4j AuraDB → local LLM writes an answer grounded in the rows
                                                     + a source statement: explicit or inferred
```

> Status: work in progress. This README is a draft and is completed as the steps land.

## Repository layout

| Path | Contents |
|---|---|
| `data/` | Source text links and the flat entity/relationship list |
| `cypher/01_lpg.cypher` | Task 1: the LPG as hand-written `CREATE` statements |
| `ontology/build_ontology.py` → `ontology/lotr.ttl` | Task 2: the RDFS ontology, written with rdflib |
| `ontology/load_ontology.py` | Loads the ontology into Neo4j with rdflib-neo4j |
| `cypher/02_instance_of.cypher` | Links every node to its ontology class (`INSTANCE_OF`) |
| `cypher/03_domain_range_check.cypher` | Checks relationships against `rdfs:domain` / `rdfs:range` |
| `cypher/04_inference.cypher` | Inference rules; the relationships they create carry `inferred: true` |
| `chatbot/graphrag.py`, `chatbot/prompts.py`, `chatbot/fewshot.yaml` | Task 3: the GraphRAG pipeline and its prompts |
| `chatbot/graphrag_chatbot.ipynb` | The chatbot notebook (Google Colab or local Jupyter) |
| `eval/questions.yaml`, `eval/run_eval.py`, `eval/results/` | Test questions with gold queries, the evaluation script and its results |
| `scripts/run_cypher.py` | Runs a `.cypher` file statement by statement |
| `docs/` | Project plan and learning notes (Turkish), failure log, AI-use log |

## Setup (local)

1. Create a free Neo4j AuraDB instance at <https://console.neo4j.io> and keep the credentials file it offers (the password is shown only once).
2. Create the Python environment:
   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. `cp .env.example .env`, then fill in `NEO4J_URI`, `NEO4J_USERNAME` and `NEO4J_PASSWORD` from the credentials file.
4. Install [Ollama](https://ollama.com) and pull the model: `ollama pull qwen3:8b`.

Run every command below from the repository root.

## Build the knowledge graph (in this order)

```bash
python -m scripts.run_cypher cypher/01_lpg.cypher                 # Task 1: the LPG
python -m ontology.build_ontology                                 # Task 2: write ontology/lotr.ttl
python -m ontology.load_ontology                                  #   load it with rdflib-neo4j
python -m scripts.run_cypher cypher/02_instance_of.cypher         #   INSTANCE_OF links
python -m scripts.run_cypher cypher/03_domain_range_check.cypher  #   domain/range check
python -m scripts.run_cypher cypher/04_inference.cypher           #   inference rules
python -m scripts.run_cypher cypher/03_domain_range_check.cypher  #   check again, now including inferred relationships
```

## Chatbot

```bash
python -m chatbot.graphrag "Who is Gandalf?"   # one question: shows the Cypher, raw rows, answer and source
python -m chatbot.graphrag                     # interactive mode
python -m chatbot.graphrag --show-schema       # what the LLM is told about the graph
```

## Evaluation

```bash
python -m eval.run_eval --check                # do all gold queries and few-shot examples run?
python -m eval.run_eval --split dev            # tune on dev questions
python -m eval.run_eval --split test --model qwen2.5-coder:7b --name coder7b
```

## Google Colab

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/mirzakarlidag/INF_528_HW4/blob/main/chatbot/graphrag_chatbot.ipynb)

`chatbot/graphrag_chatbot.ipynb` runs the chatbot end to end in Colab. It clones this repository, installs the requirements and Ollama, and pulls the same model onto a T4 GPU runtime. It connects to AuraDB with the Colab Secrets `NEO4J_URI`, `NEO4J_USERNAME` and `NEO4J_PASSWORD`. The same notebook also runs locally in Jupyter.

## Secrets

No credentials are stored in this repository. Locally they live in `.env` (gitignored); in Google Colab they live under Secrets with the same names.
