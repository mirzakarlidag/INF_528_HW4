// =============================================================================
// Task 2: inference rules. Every relationship created here gets `inferred: true` and a
// `rule` property naming the rule, so the chatbot can say where an answer came from.
// Safe to re-run (MERGE never creates duplicates). To undo all inference:
//   MATCH ()-[r {inferred: true}]->() DELETE r;
// Run with:  python -m scripts.run_cypher cypher/04_inference.cypher
// =============================================================================

// R1: COMPANION_OF (members of the same group are companions)
// >>> To be written by B. Hints:
//   * find two different characters a and b that are both MEMBER_OF the same Group g;
//   * the relation is symmetric, so create it only once per pair: WHERE a.name < b.name;
//   * MERGE (a)-[r:COMPANION_OF]->(b), then SET r.inferred = true, r.rule = 'R1', r.via = g.name;
//   * expected with the 9 members of the Fellowship: 9 * 8 / 2 = 36 relationships.


// R2: RDFS subclass entailment (rule rdfs9). If n is an instance of class C and C is a
// subclass of D, directly or through a chain, then n is also an instance of D.
// Example: Gandalf INSTANCE_OF Wizard, Wizard subClassOf Maia, Maia subClassOf Character
//          => Gandalf INSTANCE_OF Maia and Gandalf INSTANCE_OF Character (both inferred).
MATCH (n)-[:INSTANCE_OF]->(:Class)-[:subClassOf*1..]->(parent:Class)
WHERE NOT n:Resource
MERGE (n)-[r:INSTANCE_OF]->(parent)
ON CREATE SET r.inferred = true, r.rule = 'R2';

// Check: how many relationships each rule created.
MATCH ()-[r {inferred: true}]->()
RETURN type(r) AS relationship, r.rule AS rule, count(*) AS created
ORDER BY rule;
