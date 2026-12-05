"""Build the small RDFS ontology for our Lord of the Rings graph and save it as Turtle.

Usage (from the repository root):
    python -m ontology.build_ontology        # writes ontology/lotr.ttl

The ontology is the *schema-level* knowledge that the plain property graph (LPG) lacks:
  * classes (rdfs:Class) and a class hierarchy (rdfs:subClassOf), e.g. Hobbit ⊑ Character;
  * for each relationship type, which class it starts from (rdfs:domain) and which
    class it points to (rdfs:range), e.g. MEMBER_OF goes from a Character to a Group.

IMPORTANT: every name below must be spelled exactly like the node labels and
relationship types in cypher/01_lpg.cypher, because cypher/02_instance_of.cypher
links graph nodes to class nodes by matching these names.
"""
from __future__ import annotations

from pathlib import Path

from rdflib import Graph, Literal, Namespace
from rdflib.namespace import RDF, RDFS

LOTR = Namespace("http://example.org/lotr#")
OUTPUT = Path(__file__).with_name("lotr.ttl")

# class -> (superclass or None, short description)
CLASSES: dict[str, tuple[str | None, str]] = {
    "Character": (None, "A person or being who acts in the story."),
    "Place": (None, "A region, realm, settlement or landmark of Middle-earth."),
    "Artifact": (None, "A named object of importance, such as a ring or a sword."),
    "Group": (None, "A company of characters, such as the Fellowship of the Ring."),
    "Hobbit": ("Character", "A Hobbit of the Shire."),
    "Man": ("Character", "A member of the race of Men."),
    "Elf": ("Character", "A member of the Elves."),
    "Dwarf": ("Character", "A member of the Dwarves."),
    "Maia": ("Character", "A Maia: an angelic spirit, e.g. Sauron or the Wizards."),
    "Wizard": ("Maia", "One of the Istari (Wizards), Maiar sent to Middle-earth."),
}

# relationship type -> (domain class, range class)
PROPERTIES: dict[str, tuple[str, str]] = {
    "MEMBER_OF": ("Character", "Group"),
    "LEADS": ("Character", "Group"),
    "CARRIES": ("Character", "Artifact"),
    "PREVIOUSLY_CARRIED": ("Character", "Artifact"),
    "FORGED_BY": ("Artifact", "Character"),
    "FORGED_IN": ("Artifact", "Place"),
    "FROM": ("Character", "Place"),
    "RULES": ("Character", "Place"),
    "DIED_AT": ("Character", "Place"),
    "FELL_AT": ("Character", "Place"),
    "LOCATED_IN": ("Place", "Place"),
    "ROUTE_TO": ("Place", "Place"),
    # Produced by inference rule R1 (cypher/04_inference.cypher), not written by hand:
    "COMPANION_OF": ("Character", "Character"),
}


def build() -> Graph:
    g = Graph()
    g.bind("lotr", LOTR)
    g.bind("rdfs", RDFS)

    for name, (parent, description) in CLASSES.items():
        g.add((LOTR[name], RDF.type, RDFS.Class))
        g.add((LOTR[name], RDFS.label, Literal(name)))
        g.add((LOTR[name], RDFS.comment, Literal(description)))
        if parent:
            g.add((LOTR[name], RDFS.subClassOf, LOTR[parent]))

    for name, (domain, range_) in PROPERTIES.items():
        for cls in (domain, range_):
            if cls not in CLASSES:
                raise ValueError(f"{name}: unknown class {cls!r}")
        g.add((LOTR[name], RDF.type, RDF.Property))
        g.add((LOTR[name], RDFS.label, Literal(name)))
        g.add((LOTR[name], RDFS.domain, LOTR[domain]))
        g.add((LOTR[name], RDFS.range, LOTR[range_]))

    return g


def main() -> None:
    g = build()
    g.serialize(OUTPUT, format="turtle")
    subclass_links = sum(1 for _ in g.triples((None, RDFS.subClassOf, None)))
    print(
        f"Wrote {OUTPUT} ({len(g)} triples): {len(CLASSES)} classes, "
        f"{subclass_links} subClassOf links, {len(PROPERTIES)} properties with domain and range."
    )


if __name__ == "__main__":
    main()
