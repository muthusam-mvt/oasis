"""
data_pipeline/graph_writer.py
──────────────────────────────
Writes enriched article entities and relationships into the O.A.S.I.S.
Knowledge Graph.

Dual-mode operation:
  Neo4j Mode:   Connects to Neo4j via Bolt (configured in .env).
                Uses Cypher MERGE to avoid duplicate nodes.
  Fallback Mode: In-memory graph backed by an optional SQLite file.
                 Exposes the same API — use this when Neo4j is unavailable.

Node Labels:  Chokepoint | Vessel | Route | Commodity | Event
Relationships: ATTACKS | PASSES_THROUGH | TRANSPORTS | TARGETS
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Generator, Optional

from dotenv import load_dotenv
from loguru import logger

load_dotenv()

# ─── Configuration ────────────────────────────────────────────────────────────

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "oasis_password")

BASE_DIR = Path(__file__).resolve().parent.parent
FALLBACK_DB_PATH = BASE_DIR / "oasis_graph.db"

# ─── Chokepoint Metadata (static reference data) ──────────────────────────────

CHOKEPOINT_META = {
    "Strait of Hormuz": {"lat": 26.5918, "lon": 56.4610, "base_risk": 0.65, "oil_transit_pct": 0.21},
    "Bab-el-Mandeb":    {"lat": 12.5875, "lon": 43.4583, "base_risk": 0.70, "oil_transit_pct": 0.09},
    "Suez Canal":       {"lat": 30.4549, "lon": 32.5498, "base_risk": 0.45, "oil_transit_pct": 0.12},
    "Strait of Malacca":{"lat": 2.5000,  "lon": 102.0,   "base_risk": 0.30, "oil_transit_pct": 0.16},
    "Cape of Good Hope":{"lat": -34.3568,"lon": 18.4740,  "base_risk": 0.15, "oil_transit_pct": 0.05},
    "Strait of Gibraltar":{"lat": 35.9731,"lon": -5.6047, "base_risk": 0.20, "oil_transit_pct": 0.08},
    "Persian Gulf":     {"lat": 26.0,    "lon": 52.0,    "base_risk": 0.55, "oil_transit_pct": 0.18},
    "Gulf of Aden":     {"lat": 12.5,    "lon": 46.0,    "base_risk": 0.60, "oil_transit_pct": 0.10},
    "Red Sea":          {"lat": 20.0,    "lon": 38.0,    "base_risk": 0.55, "oil_transit_pct": 0.11},
    "Gulf of Oman":     {"lat": 23.0,    "lon": 58.0,    "base_risk": 0.50, "oil_transit_pct": 0.12},
    "Arabian Sea":      {"lat": 15.0,    "lon": 65.0,    "base_risk": 0.35, "oil_transit_pct": 0.08},
}

ROUTE_META = {
    "Hormuz-Mumbai-Primary": {
        "chokepoints": ["Strait of Hormuz", "Arabian Sea"],
        "distance_nm": 1420,
        "base_days": 5,
        "description": "Primary Gulf-India tanker route via Strait of Hormuz",
    },
    "Hormuz-Cape-Mumbai-Alternate": {
        "chokepoints": ["Strait of Hormuz", "Cape of Good Hope"],
        "distance_nm": 11500,
        "base_days": 28,
        "description": "Long-haul Cape bypass for Gulf-India tankers",
    },
    "Suez-Mumbai-Egypt": {
        "chokepoints": ["Suez Canal", "Red Sea", "Bab-el-Mandeb"],
        "distance_nm": 4350,
        "base_days": 12,
        "description": "West Africa / Mediterranean crude via Suez Canal",
    },
    "Malacca-Mumbai-SEA": {
        "chokepoints": ["Strait of Malacca", "Arabian Sea"],
        "distance_nm": 5800,
        "base_days": 16,
        "description": "Southeast Asian crude via Malacca Strait",
    },
    "Bab-Mumbai-Aden": {
        "chokepoints": ["Bab-el-Mandeb", "Gulf of Aden"],
        "distance_nm": 2100,
        "base_days": 7,
        "description": "East Africa / Red Sea crude via Bab-el-Mandeb",
    },
}


# ╔════════════════════════════════════════════════════════════════════╗
# ║  IN-MEMORY / SQLITE FALLBACK GRAPH                                ║
# ╚════════════════════════════════════════════════════════════════════╝

class FallbackGraph:
    """
    Lightweight in-memory + SQLite graph store.
    Mirrors the Neo4j API surface used by GraphWriter.
    """

    def __init__(self, db_path: Path = FALLBACK_DB_PATH):
        self.db_path = db_path
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._init_schema()
        logger.info(f"[Graph] Fallback SQLite graph initialised at {db_path}")

    def _init_schema(self):
        cur = self._conn.cursor()
        cur.executescript("""
            CREATE TABLE IF NOT EXISTS nodes (
                id TEXT PRIMARY KEY,
                label TEXT NOT NULL,
                name TEXT NOT NULL,
                properties TEXT NOT NULL DEFAULT '{}'
            );

            CREATE TABLE IF NOT EXISTS edges (
                id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                rel_type TEXT NOT NULL,
                target_id TEXT NOT NULL,
                properties TEXT NOT NULL DEFAULT '{}',
                FOREIGN KEY(source_id) REFERENCES nodes(id),
                FOREIGN KEY(target_id) REFERENCES nodes(id)
            );

            CREATE INDEX IF NOT EXISTS idx_nodes_name  ON nodes(name);
            CREATE INDEX IF NOT EXISTS idx_nodes_label ON nodes(label);
            CREATE INDEX IF NOT EXISTS idx_edges_rel   ON edges(rel_type);
        """)
        self._conn.commit()

    def merge_node(self, label: str, name: str, props: dict = None) -> str:
        """MERGE a node by (label, name). Returns node ID."""
        cur = self._conn.cursor()
        cur.execute(
            "SELECT id, properties FROM nodes WHERE label=? AND name=?",
            (label, name)
        )
        row = cur.fetchone()
        if row:
            node_id = row[0]
            existing = json.loads(row[1])
            if props:
                existing.update(props)
                cur.execute(
                    "UPDATE nodes SET properties=? WHERE id=?",
                    (json.dumps(existing), node_id)
                )
                self._conn.commit()
            return node_id
        else:
            node_id = str(uuid.uuid4())
            cur.execute(
                "INSERT INTO nodes(id, label, name, properties) VALUES(?,?,?,?)",
                (node_id, label, name, json.dumps(props or {}))
            )
            self._conn.commit()
            return node_id

    def merge_edge(self, source_id: str, rel_type: str, target_id: str, props: dict = None) -> str:
        """MERGE an edge. Returns edge ID."""
        cur = self._conn.cursor()
        cur.execute(
            "SELECT id FROM edges WHERE source_id=? AND rel_type=? AND target_id=?",
            (source_id, rel_type, target_id)
        )
        row = cur.fetchone()
        if row:
            return row[0]
        edge_id = str(uuid.uuid4())
        cur.execute(
            "INSERT INTO edges(id, source_id, rel_type, target_id, properties) VALUES(?,?,?,?,?)",
            (edge_id, source_id, rel_type, target_id, json.dumps(props or {}))
        )
        self._conn.commit()
        return edge_id

    def get_all_nodes(self, label: Optional[str] = None) -> list[dict]:
        cur = self._conn.cursor()
        if label:
            cur.execute("SELECT id, label, name, properties FROM nodes WHERE label=?", (label,))
        else:
            cur.execute("SELECT id, label, name, properties FROM nodes")
        rows = cur.fetchall()
        return [
            {"id": r[0], "label": r[1], "name": r[2], **json.loads(r[3])}
            for r in rows
        ]

    def get_all_edges(self) -> list[dict]:
        cur = self._conn.cursor()
        cur.execute("""
            SELECT e.id, sn.label, sn.name, e.rel_type, tn.label, tn.name, e.properties
            FROM edges e
            JOIN nodes sn ON e.source_id = sn.id
            JOIN nodes tn ON e.target_id = tn.id
        """)
        return [
            {
                "id": r[0],
                "source_label": r[1], "source": r[2],
                "relation": r[3],
                "target_label": r[4], "target": r[5],
                "properties": json.loads(r[6]),
            }
            for r in cur.fetchall()
        ]

    def run_query(self, query: str, params: dict = None) -> list[dict]:
        """Stub for compatibility — returns empty for unsupported queries."""
        logger.debug(f"[Graph Fallback] Query not executed (fallback mode): {query[:80]}")
        return []

    def close(self):
        self._conn.close()


# ╔════════════════════════════════════════════════════════════════════╗
# ║  NEO4J GRAPH CLIENT                                               ║
# ╚════════════════════════════════════════════════════════════════════╝

class Neo4jGraph:
    """Thin wrapper around the neo4j Python driver."""

    def __init__(self, uri: str, user: str, password: str):
        from neo4j import GraphDatabase
        self._driver = GraphDatabase.driver(uri, auth=(user, password))
        logger.info(f"[Graph] Connected to Neo4j at {uri}")

    @contextmanager
    def session(self) -> Generator:
        with self._driver.session() as s:
            yield s

    def merge_node(self, label: str, name: str, props: dict = None) -> None:
        props = props or {}
        with self.session() as s:
            s.run(
                f"MERGE (n:{label} {{name: $name}}) SET n += $props",
                name=name, props=props
            )

    def merge_edge(
        self,
        source_label: str, source_name: str,
        rel_type: str,
        target_label: str, target_name: str,
        props: dict = None,
    ) -> None:
        props = props or {}
        with self.session() as s:
            s.run(
                f"""
                MATCH (a:{source_label} {{name: $src_name}})
                MATCH (b:{target_label} {{name: $tgt_name}})
                MERGE (a)-[r:{rel_type}]->(b)
                SET r += $props
                """,
                src_name=source_name, tgt_name=target_name, props=props
            )

    def run_query(self, query: str, params: dict = None) -> list[dict]:
        with self.session() as s:
            result = s.run(query, **(params or {}))
            return [dict(r) for r in result]

    def close(self):
        self._driver.close()


# ╔════════════════════════════════════════════════════════════════════╗
# ║  GRAPH WRITER (unified interface)                                  ║
# ╚════════════════════════════════════════════════════════════════════╝

class GraphWriter:
    """
    High-level graph writer.
    Automatically selects Neo4j or the SQLite fallback based on connectivity.
    """

    def __init__(self):
        self.backend: str = "fallback"
        self._neo4j: Optional[Neo4jGraph] = None
        self._fallback: Optional[FallbackGraph] = None
        self._init_backend()

    def _init_backend(self):
        try:
            neo = Neo4jGraph(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
            # Quick connectivity test
            neo.run_query("RETURN 1 AS ping")
            self._neo4j = neo
            self.backend = "neo4j"
            logger.success("[Graph] Using Neo4j backend.")
        except Exception as exc:
            logger.warning(f"[Graph] Neo4j unavailable ({exc}). Using SQLite fallback.")
            self._fallback = FallbackGraph()
            self.backend = "fallback"

    # ── Seed reference data ───────────────────────────────────────────

    def seed_reference_data(self):
        """Populate the graph with known chokepoints and routes."""
        logger.info("[Graph] Seeding reference chokepoints and routes...")

        for name, meta in CHOKEPOINT_META.items():
            self._merge_node("Chokepoint", name, props={
                "lat": meta["lat"], "lon": meta["lon"],
                "base_risk": meta["base_risk"],
                "oil_transit_pct": meta["oil_transit_pct"],
            })

        for route_name, meta in ROUTE_META.items():
            self._merge_node("Route", route_name, props={
                "distance_nm": meta["distance_nm"],
                "base_days": meta["base_days"],
                "description": meta["description"],
            })
            for cp in meta["chokepoints"]:
                self._merge_relationship(
                    source_label="Route", source_name=route_name,
                    rel_type="PASSES_THROUGH",
                    target_label="Chokepoint", target_name=cp,
                )

        logger.success("[Graph] Reference data seeded.")

    # ── Core write helpers ────────────────────────────────────────────

    def _merge_node(self, label: str, name: str, props: dict = None):
        if self.backend == "neo4j":
            self._neo4j.merge_node(label, name, props)
        else:
            self._fallback.merge_node(label, name, props)

    def _merge_relationship(
        self,
        source_label: str, source_name: str,
        rel_type: str,
        target_label: str, target_name: str,
        props: dict = None,
    ):
        if self.backend == "neo4j":
            self._neo4j.merge_edge(
                source_label, source_name,
                rel_type,
                target_label, target_name,
                props,
            )
        else:
            src_id = self._fallback.merge_node(source_label, source_name)
            tgt_id = self._fallback.merge_node(target_label, target_name)
            self._fallback.merge_edge(src_id, rel_type, tgt_id, props)

    # ── Article → Graph ───────────────────────────────────────────────

    def write_article(self, article: dict) -> dict:
        """
        Write all entities and relationships from an enriched article into the graph.

        Args:
            article: Enriched article dict with 'entities' and 'relations' keys.

        Returns:
            Summary dict of what was written.
        """
        entities = article.get("entities", {})
        relations = article.get("relations", [])
        timestamp = article.get("published", datetime.now(timezone.utc).isoformat())
        source_url = article.get("url", "")

        written_nodes = 0
        written_edges = 0

        # ── Write entity nodes ────────────────────────────────────────
        label_map = {
            "CHOKEPOINT": "Chokepoint",
            "MILITARY_VESSEL": "Vessel",
            "ATTACK_TYPE": "Event",
            "COMMODITY": "Commodity",
        }
        for entity_label, graph_label in label_map.items():
            for entity_name in entities.get(entity_label, []):
                props = {"last_seen": timestamp, "source_url": source_url}
                if entity_label == "ATTACK_TYPE":
                    props["severity"] = article.get("estimated_severity", 0.5)
                    props["description"] = entity_name
                self._merge_node(graph_label, entity_name, props)
                written_nodes += 1

        # ── Write relationships ───────────────────────────────────────
        label_map_rel = {
            "CHOKEPOINT": "Chokepoint",
            "MILITARY_VESSEL": "Vessel",
            "ATTACK_TYPE": "Event",
            "COMMODITY": "Commodity",
        }
        for rel in relations:
            src_label = label_map_rel.get(rel["source_type"], "Event")
            tgt_label = label_map_rel.get(rel["target_type"], "Chokepoint")
            self._merge_relationship(
                source_label=src_label, source_name=rel["source"],
                rel_type=rel["relation"],
                target_label=tgt_label, target_name=rel["target"],
                props={"confidence": rel.get("confidence", 0.7), "timestamp": timestamp},
            )
            written_edges += 1

        logger.debug(
            f"[Graph] '{article.get('title', '')[:40]}' → "
            f"+{written_nodes} nodes, +{written_edges} edges"
        )
        return {"nodes_written": written_nodes, "edges_written": written_edges}

    def write_batch(self, articles: list[dict]) -> dict:
        """Write a batch of enriched articles to the graph."""
        total_nodes = 0
        total_edges = 0
        for art in articles:
            result = self.write_article(art)
            total_nodes += result["nodes_written"]
            total_edges += result["edges_written"]
        logger.info(
            f"[Graph] Batch complete: +{total_nodes} nodes, +{total_edges} edges "
            f"from {len(articles)} articles."
        )
        return {"nodes_written": total_nodes, "edges_written": total_edges}

    # ── Graph Read Helpers (used by risk engine & agents) ─────────────

    def get_chokepoints(self) -> list[dict]:
        if self.backend == "neo4j":
            return self._neo4j.run_query(
                "MATCH (c:Chokepoint) RETURN c.name AS name, c.lat AS lat, "
                "c.lon AS lon, c.base_risk AS base_risk, "
                "c.oil_transit_pct AS oil_transit_pct"
            )
        return self._fallback.get_all_nodes("Chokepoint")

    def get_recent_events(self, n: int = 50) -> list[dict]:
        if self.backend == "neo4j":
            return self._neo4j.run_query(
                "MATCH (e:Event) RETURN e.description AS name, "
                "e.severity AS severity, e.last_seen AS timestamp "
                "ORDER BY e.last_seen DESC LIMIT $n",
                {"n": n}
            )
        nodes = self._fallback.get_all_nodes("Event")
        return sorted(nodes, key=lambda x: x.get("last_seen", ""), reverse=True)[:n]

    def get_events_for_chokepoint(self, chokepoint_name: str, n: int = 50) -> list[dict]:
        """
        Return recent events that have an ATTACKS or TARGETS relationship
        to the given chokepoint (or any chokepoint whose name contains the given string).
        Used by feature_builder to properly score routes.
        """
        if self.backend == "neo4j":
            return self._neo4j.run_query(
                """
                MATCH (e:Event)-[:ATTACKS]->(c:Chokepoint)
                WHERE toLower(c.name) CONTAINS toLower($name)
                RETURN e.description AS name, e.severity AS severity,
                       e.last_seen AS timestamp
                ORDER BY e.last_seen DESC LIMIT $n
                """,
                {"name": chokepoint_name, "n": n}
            )
        # Fallback: traverse edges from SQLite graph
        try:
            all_edges = self._fallback.get_all_edges()
            all_nodes = {n["id"]: n for n in self._fallback.get_all_nodes()}
            results = []
            cp_lower = chokepoint_name.lower()
            for edge in all_edges:
                if edge["relation"] not in ("ATTACKS", "TARGETS"):
                    continue
                target_name = edge.get("target", "")
                if cp_lower not in target_name.lower():
                    continue
                # Get source event node properties
                src_name = edge.get("source", "")
                # Find node by name
                matching = [v for v in all_nodes.values()
                            if v.get("name") == src_name and v.get("label") == "Event"]
                for node in matching:
                    results.append({
                        "name": node.get("name", src_name),
                        "severity": node.get("severity", 0.5),
                        "timestamp": node.get("last_seen", ""),
                    })
            return results[:n]
        except Exception as exc:
            logger.warning(f"[Graph] get_events_for_chokepoint failed: {exc}")
            return []

    def get_graph_summary(self) -> dict:
        if self.backend == "neo4j":
            result = self._neo4j.run_query(
                "MATCH (n) RETURN labels(n)[0] AS label, COUNT(n) AS count"
            )
            node_counts = {r["label"]: r["count"] for r in result}
            edge_result = self._neo4j.run_query("MATCH ()-[r]->() RETURN COUNT(r) AS total")
            edge_count = edge_result[0]["total"] if edge_result else 0
        else:
            all_nodes = self._fallback.get_all_nodes()
            node_counts: dict[str, int] = {}
            for n in all_nodes:
                node_counts[n["label"]] = node_counts.get(n["label"], 0) + 1
            edge_count = len(self._fallback.get_all_edges())

        return {"node_counts": node_counts, "edge_count": edge_count, "backend": self.backend}

    def close(self):
        if self._neo4j:
            self._neo4j.close()
        if self._fallback:
            self._fallback.close()


# ─── Module-level singleton ────────────────────────────────────────────────────

_writer_instance: Optional[GraphWriter] = None


def get_graph_writer() -> GraphWriter:
    global _writer_instance
    if _writer_instance is None:
        _writer_instance = GraphWriter()
        _writer_instance.seed_reference_data()
    return _writer_instance


if __name__ == "__main__":
    gw = get_graph_writer()
    summary = gw.get_graph_summary()
    print(f"\nGraph Summary: {json.dumps(summary, indent=2)}")

    chokepoints = gw.get_chokepoints()
    print(f"\nChokepoints ({len(chokepoints)}):")
    for cp in chokepoints[:5]:
        print(f"  {cp}")
