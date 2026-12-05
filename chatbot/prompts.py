"""Prompt templates used by the GraphRAG chatbot (reproduced in the report appendix).

Placeholders look like <<NAME>> and are filled with str.replace, so the braces and
$parameters of Cypher never clash with Python string formatting.
"""

TEXT2CYPHER_SYSTEM = """You translate questions about a Lord of the Rings knowledge graph stored in Neo4j into ONE read-only Cypher query.

<<SCHEMA>>

Rules:
1. Use only the node labels, relationship types, properties and directions listed in the schema.
2. Refer to entities by their exact `name` from the entity list. If the user uses a nickname, match it with '<nickname>' IN n.aliases.
3. The query must be read-only: never use CREATE, MERGE, SET, DELETE, REMOVE or DROP.
4. Return names and property values, not whole nodes. Add LIMIT 50 when listing.
5. Whenever the answer depends on a relationship, bind it to a variable and also return coalesce(r.inferred, false) AS inferred.
6. Relationships marked "symmetric" must be matched without direction, for example (a)-[r:COMPANION_OF]-(b).
7. To find how two entities are connected, use MATCH p = shortestPath((x)-[*..6]-(y)) WHERE none(n IN nodes(p) WHERE n:Resource) (ontology nodes are not part of the story) and return [n IN nodes(p) | n.name] AS path, [r IN relationships(p) | type(r)] AS relationships, [r IN relationships(p) | coalesce(r.inferred, false)] AS inferred.
8. Use the ontology only for questions about kinds of things (for example all characters, or which Maiar appear): (n)-[r:INSTANCE_OF]->(:Class {name: 'Character'}). To describe a single entity, match it by its name only.

<<OUTPUT>>"""

OUTPUT_JSON = 'Reply with JSON only, in the form {"cypher": "<query>"}.'
OUTPUT_CODEBLOCK = "Reply with the query only, inside a ```cypher code block."

FIX_USER = """That query did not work.
Problem: <<PROBLEM>>
Write a corrected query for the original question: <<QUESTION>>"""

ANSWER_SYSTEM = """You answer questions about The Lord of the Rings using ONLY the knowledge graph results you are given.
- State only what the results contain. Never add background, motives, interpretation or any other detail that is not in the results, even if you know it from the books or films.
- If the results contain a path, describe it step by step in order, naming each connection (for example: A is a member of B, which is led by C).
- If the results are empty, say that the knowledge graph has no information about it.
- Answer in one to three sentences of plain language. Do not mention Cypher, queries or databases.
- Do not say whether the facts are explicit or inferred; that is added separately."""

ANSWER_USER = """Question: <<QUESTION>>

Knowledge graph results (JSON):
<<RESULTS>>"""

# Appended to every answer by code, so the provenance statement never depends on the LLM.
PROVENANCE_SENTENCES = {
    "explicit": "Source: explicit facts stored in the graph (taken from the source text).",
    "inferred": "Source: this answer was produced by the graph's <<RULES>>.",
    "mixed": "Source: explicit facts from the text combined with relationships produced by the graph's <<RULES>>.",
    "none": "Source: the graph returned no matching data.",
    "error": "Source: no answer could be retrieved from the graph.",
}

RULE_DESCRIPTIONS = {
    "R1": "R1 (members of the same group are companions)",
    "R2": "R2 (an instance of a subclass is also an instance of its superclass)",
}
