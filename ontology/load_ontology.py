"""Load the RDFS ontology (ontology/lotr.ttl) into Neo4j with rdflib-neo4j.

Usage (from the repository root):
    python -m ontology.load_ontology            # load (safe to re-run)
    python -m ontology.load_ontology --reset    # first delete the previously loaded ontology

How rdflib-neo4j stores RDF in the property graph (vocabulary strategy IGNORE):
  * every RDF resource becomes a node labelled :Resource with a `uri` property;
  * rdf:type becomes a node label, so classes get :Class and properties get :Property;
  * triples between two resources become relationships named after the predicate's
    local name: rdfs:subClassOf -> :subClassOf, rdfs:domain -> :domain, rdfs:range -> :range;
  * triples with a literal value become node properties (rdfs:label -> `label`).
The next step (cypher/02_instance_of.cypher) links our graph nodes to these class nodes.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from rdflib import Graph
from rdflib_neo4j import HANDLE_VOCAB_URI_STRATEGY, Neo4jStore, Neo4jStoreConfig

from settings import get_setting, neo4j_database, neo4j_driver

TTL_PATH = Path(__file__).with_name("lotr.ttl")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="delete existing :Resource nodes before loading")
    args = parser.parse_args()

    if not TTL_PATH.exists():
        raise SystemExit(f"{TTL_PATH} not found: run `python -m ontology.build_ontology` first.")

    driver = neo4j_driver()
    database = neo4j_database()
    with driver.session(database=database) as session:
        # rdflib-neo4j requires this constraint: one node per URI.
        session.run(
            "CREATE CONSTRAINT n10s_unique_uri IF NOT EXISTS FOR (r:Resource) REQUIRE r.uri IS UNIQUE"
        ).consume()
        if args.reset:
            deleted = session.run("MATCH (r:Resource) DETACH DELETE r").consume().counters.nodes_deleted
            print(f"Deleted {deleted} ontology nodes.")

    config = Neo4jStoreConfig(
        auth_data={
            "uri": get_setting("NEO4J_URI"),
            "database": database,
            "user": get_setting("NEO4J_USERNAME", "neo4j"),
            "pwd": get_setting("NEO4J_PASSWORD"),
        },
        handle_vocab_uri_strategy=HANDLE_VOCAB_URI_STRATEGY.IGNORE,
        batching=True,
    )
    store_graph = Graph(store=Neo4jStore(config=config))
    store_graph.parse(TTL_PATH, format="ttl")
    store_graph.close(True)  # commit the last batch

    with driver.session(database=database) as session:
        nodes = session.run(
            "MATCH (r:Resource) RETURN [l IN labels(r) WHERE l <> 'Resource'] AS labels, count(*) AS n ORDER BY n DESC"
        ).data()
        rels = session.run(
            "MATCH (:Resource)-[x]->(:Resource) RETURN type(x) AS type, count(*) AS n ORDER BY type"
        ).data()
    driver.close()

    print(f"Loaded {TTL_PATH.name} into database '{database}'.")
    print("Ontology nodes by label:", {"+".join(row["labels"]) or "(none)": row["n"] for row in nodes})
    print("Ontology relationships:", {row["type"]: row["n"] for row in rels})
    print("Next: python -m scripts.run_cypher cypher/02_instance_of.cypher")


if __name__ == "__main__":
    main()
