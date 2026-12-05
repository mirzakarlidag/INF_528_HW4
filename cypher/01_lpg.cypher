// =============================================================================
// Task 1: Labeled Property Graph (LPG) for The Fellowship of the Ring
// Written by: <A>          Source text: data/sources.md
// Run with:   python -m scripts.run_cypher cypher/01_lpg.cypher
//
// Team conventions (the ontology and the chatbot depend on them):
//   * One label per node, spelled exactly like the ontology classes:
//       Hobbit, Man, Elf, Dwarf, Maia, Wizard, Place, Artifact, Group
//   * Every node has a unique `name` (full name, e.g. 'Frodo Baggins').
//     Characters: `aliases` (list, e.g. ['Frodo']), `race`, `title`, `description`.
//     Places: `type` ('region', 'settlement', 'mountain', ...), `description`.
//   * Relationship types and directions:
//       (Character)-[:MEMBER_OF]->(Group)        (Character)-[:LEADS]->(Group)
//       (Character)-[:CARRIES]->(Artifact)       (Character)-[:PREVIOUSLY_CARRIED]->(Artifact)
//       (Artifact)-[:FORGED_BY]->(Character)     (Artifact)-[:FORGED_IN]->(Place)
//       (Character)-[:FROM]->(Place)             (Character)-[:RULES]->(Place)
//       (Character)-[:DIED_AT]->(Place)          (Character)-[:FELL_AT]->(Place)
//       (Place)-[:LOCATED_IN]->(Place)           (Place)-[:ROUTE_TO {order: 1}]->(Place)
//   * Do NOT write COMPANION_OF here: the inference rule in Task 2 creates it.
//   * End every statement with ; at the end of a line (run_cypher.py splits on it).
//   * Recommended first statement, so the file can be re-run from scratch
//     (it keeps the ontology nodes; afterwards re-run 02_instance_of and 04_inference):
//       MATCH (n) WHERE NOT n:Resource DETACH DELETE n;
// =============================================================================
