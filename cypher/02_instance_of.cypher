// =============================================================================
// Task 2: link every LPG node to its ontology class with INSTANCE_OF
// Run after:  python -m ontology.load_ontology
// Run with:   python -m scripts.run_cypher cypher/02_instance_of.cypher
// =============================================================================

// 1) Give every ontology node a `name`: the part of its URI after '#'
//    (http://example.org/lotr#Hobbit -> 'Hobbit'), so it can be compared with graph labels.
MATCH (r:Resource)
WHERE r.uri CONTAINS '#'
SET r.name = split(r.uri, '#')[-1];

// 2) For each label of each graph node, find the class with the same name and link them.
//    These links are asserted, not inferred, so they get no `inferred` flag.
MATCH (n)
WHERE NOT n:Resource
UNWIND labels(n) AS label
MATCH (c:Class {name: label})
MERGE (n)-[:INSTANCE_OF]->(c);

// 3) Check: graph nodes that found no class. Expected: no rows.
MATCH (n)
WHERE NOT n:Resource AND NOT (n)-[:INSTANCE_OF]->(:Class)
RETURN labels(n) AS labels, n.name AS name;

// 4) Overview: number of instances per class.
MATCH (n)-[:INSTANCE_OF]->(c:Class)
RETURN c.name AS class, count(n) AS instances
ORDER BY class;
