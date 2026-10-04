import logging
from contextlib import contextmanager

from neo4j import GraphDatabase

from app.config import settings

logger = logging.getLogger(__name__)
_driver = None

class GraphUnavailable(RuntimeError):
    pass

def driver():
    global _driver
    if _driver is None:
        _driver = GraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password))
    return _driver

def health_check() -> bool:
    try:
        driver().verify_connectivity()
        return True
    except Exception as exc:
        logger.warning("Neo4j unavailable: %s", exc)
        return False

@contextmanager
def session():
    try:
        with driver().session() as graph_session:
            yield graph_session
    except Exception as exc:
        raise GraphUnavailable("Neo4j is unavailable") from exc

def run(query: str, parameters: dict | None = None) -> list[dict]:
    with session() as graph_session:
        return [record.data() for record in graph_session.run(query, parameters or {})]

def close_driver() -> None:
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None
