// =============================================================================
// Task 2: check every relationship against the rdfs:domain / rdfs:range declared in
// the ontology. The start node satisfies the domain if it is an INSTANCE_OF the domain
// class or of any of its subclasses (that is what -[:subClassOf*0..]-> expresses);
// the end node and the range are checked the same way.
// Run after cypher/02_instance_of.cypher, and again after cypher/04_inference.cypher
// (relationships created by the rules must respect the ontology too).
// Run with:  python -m scripts.run_cypher cypher/03_domain_range_check.cypher
// =============================================================================

// 1) Summary: one row per relationship type with a declared domain and range.
MATCH (p:Property)-[:domain]->(d:Class), (p)-[:range]->(rg:Class)
OPTIONAL MATCH (a)-[r]->(b)
WHERE type(r) = p.name
WITH p, d, rg, r,
     EXISTS { (a)-[:INSTANCE_OF]->(:Class)-[:subClassOf*0..]->(d) } AS domain_ok,
     EXISTS { (b)-[:INSTANCE_OF]->(:Class)-[:subClassOf*0..]->(rg) } AS range_ok
RETURN p.name AS relationship, d.name AS domain, rg.name AS range,
       count(r) AS checked,
       sum(CASE WHEN r IS NOT NULL AND NOT (domain_ok AND range_ok) THEN 1 ELSE 0 END) AS violations
ORDER BY relationship;

// 2) Details: every violating relationship. Expected: no rows.
MATCH (p:Property)-[:domain]->(d:Class), (p)-[:range]->(rg:Class)
MATCH (a)-[r]->(b)
WHERE type(r) = p.name
  AND NOT (EXISTS { (a)-[:INSTANCE_OF]->(:Class)-[:subClassOf*0..]->(d) }
           AND EXISTS { (b)-[:INSTANCE_OF]->(:Class)-[:subClassOf*0..]->(rg) })
RETURN p.name AS relationship, a.name AS from_node, labels(a) AS from_labels,
       b.name AS to_node, labels(b) AS to_labels,
       d.name AS expected_domain, rg.name AS expected_range;

// 3) Relationship types used in the graph but not declared in the ontology (informational).
MATCH (a)-[r]->(b)
WHERE NOT a:Resource AND NOT b:Resource
  AND NOT EXISTS { MATCH (p:Property {name: type(r)}) }
RETURN type(r) AS undeclared_relationship, count(*) AS uses;
