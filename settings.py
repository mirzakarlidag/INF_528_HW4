"""Shared settings and Neo4j helpers used by every script in this repository.

Settings are read, in this order, from:
  1. Google Colab secrets (when running inside Colab),
  2. environment variables,
  3. a local `.env` file in the repository root (gitignored; copy `.env.example`).

Nothing secret is ever written into the repository.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from neo4j import Driver, GraphDatabase

REPO_ROOT = Path(__file__).resolve().parent

try:
    from dotenv import load_dotenv

    load_dotenv(REPO_ROOT / ".env")
except ImportError:  # python-dotenv is optional (e.g. in Colab we use secrets)
    pass


def get_setting(name: str, default: str | None = None) -> str | None:
    """Return a setting from Colab secrets, the environment or .env (in that order)."""
    try:
        from google.colab import userdata  # type: ignore[import-not-found]

        value = userdata.get(name)
        if value:
            return value
    except Exception:  # not in Colab, or this secret is not defined there
        pass
    return os.environ.get(name, default)


def neo4j_database() -> str:
    return get_setting("NEO4J_DATABASE", "neo4j") or "neo4j"


def neo4j_driver() -> Driver:
    """Open a connection to the Neo4j database described by the NEO4J_* settings."""
    uri = get_setting("NEO4J_URI")
    user = get_setting("NEO4J_USERNAME", "neo4j")
    password = get_setting("NEO4J_PASSWORD")
    if not uri or not password:
        raise RuntimeError(
            "NEO4J_URI / NEO4J_PASSWORD are not set. Copy .env.example to .env and fill it in "
            "(in Colab: add them under Secrets)."
        )
    driver = GraphDatabase.driver(uri, auth=(user, password))
    driver.verify_connectivity()
    return driver


_STATEMENT_END = re.compile(r";[ \t]*(?:\r?\n|$)")


def split_cypher(text: str) -> list[str]:
    """Split a .cypher file into statements.

    A statement ends with a semicolon at the end of a line. Lines that are only
    `//` comments are dropped; statements that contain nothing else are skipped.
    """
    statements = []
    for chunk in _STATEMENT_END.split(text):
        code = "\n".join(
            line for line in chunk.splitlines() if not line.strip().startswith("//")
        ).strip()
        if code:
            statements.append(code)
    return statements
