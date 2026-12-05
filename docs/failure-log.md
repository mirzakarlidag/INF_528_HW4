# Failure Log: what went wrong in the chatbot and how we fixed it

Material for the report's section on wrong queries and their fixes. Add one entry per problem:
what happened, why, what we changed, and how we checked the change.

The entries dated 2026-12-05 were observed while developing the pipeline. They come from a
small test graph made only for testing (not our LPG) and the model `qwen3:8b`. Failures seen
on our own graph during the evaluation runs should be added below them.

## 2026-12-05: path query ran through the ontology layer

- **Question:** "How can one get from Frodo to Mordor?"
- **What happened:** The model wrote a correct `shortestPath` query, but the path found was
  `Frodo Baggins -INSTANCE_OF-> Character <-INSTANCE_OF- Sauron -RULES-> Mordor`.
- **Why:** Once rule R2 has linked every character to the superclass `Character`, any two
  characters are only two hops apart through that class node. The shortest path therefore
  used the ontology instead of the story. Inference changes the shape of the graph, and
  path queries have to account for it.
- **Fix:** Rule 7 of the Text2Cypher prompt, and the path example in `chatbot/fewshot.yaml`,
  now exclude ontology nodes: `WHERE none(n IN nodes(p) WHERE n:Resource)`.
- **After:** `Frodo Baggins -CARRIES-> The One Ring -FORGED_BY-> Sauron -RULES-> Mordor`.

## 2026-12-05: answers added facts that were not in the results

- **Question:** "Who is Gandalf?" (and others)
- **What happened:** The answer included "He is a key figure in the quest to destroy the One
  Ring", which is not in the returned rows. The model had added it from its own training.
- **Why:** The answer prompt said to base the answer on the results, but it did not
  explicitly forbid background knowledge, and small models fill gaps readily.
- **Fix:** The answer prompt (`ANSWER_SYSTEM` in `chatbot/prompts.py`) now forbids any detail
  that is not in the results, asks for paths to be described step by step, and limits
  answers to one to three sentences.
- **After:** On six test questions the answers only restate the rows, e.g. "Gandalf is a
  Wizard and a Maia. He is known as the Wizard who guides the Fellowship."

## 2026-12-05: entity question joined an unnecessary class

- **Question:** "Who is Gandalf?"
- **What happened:** The query was
  `MATCH (c {name: 'Gandalf'})-[r:INSTANCE_OF]->(:Class {name: 'Wizard'}) ...`. It worked
  here, but it returns nothing whenever the model guesses the class wrong.
- **Fix:** Rule 8 of the Text2Cypher prompt now says to use the ontology only for questions
  about kinds of things, and to describe a single entity by matching its name alone.
- **After:** `MATCH (c {name: 'Gandalf'}) RETURN c.name AS name, labels(c)[0] AS kind, ...`

## 2026-12-05: pipeline fixes found in the same runs (code, not the LLM)

- **Provenance sentence named no rule for path answers.** A path pattern such as `[*..6]`
  names no relationship type, so the code could not tell which rule produced an inferred
  link. `decide_provenance` now also reads the relationship types the query returns as
  values (`type(r)` or a path's relationship list).
- **The evaluation counted correct answers as wrong.** The first `exact` metric required the
  same columns as the gold query. "Who is Gandalf?" answered with name, race and title
  therefore scored 0. `exact` now allows extra columns: it requires the same number of rows,
  and every gold row must be found inside a different generated row.
