"""
GeoShield-Energy — Command Center Backend
Person 3 track: FastAPI orchestration layer serving the React dashboard.

Run with:
    uvicorn main:app --reload --port 8000
"""

from __future__ import annotations

import random
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional

from neo4j import GraphDatabase
import os

from fastapi import FastAPI, HTTPException
from agents import run_workflow
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(
    title="GeoShield-Energy Command Center API",
    description="Multi-agent orchestration layer for crude oil supply chain rerouting.",
    version="0.1.0",
)

# Determine allowed CORS origins from environment (comma-separated list).
# Defaults to ["*"] for local development. Set ALLOWED_ORIGINS in production.
_raw_origins = os.environ.get("ALLOWED_ORIGINS", "*")
ALLOWED_ORIGINS: list[str] = [o.strip() for o in _raw_origins.split(",") if o.strip()]

# Allow the Vite dev server (default port 5173) to hit this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Shared enums / models
# ---------------------------------------------------------------------------


class RiskLevel(str, Enum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class EntityType(str, Enum):
    CHOKEPOINT = "CHOKEPOINT"
    MILITARY_VESSEL = "MILITARY_VESSEL"
    ATTACK_TYPE = "ATTACK_TYPE"
    COMMODITY = "COMMODITY"
    ACTOR = "ACTOR"


class ThreatAlert(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    headline: str
    source: str
    entity_type: EntityType
    entity_name: str
    location: str
    risk_level: RiskLevel
    disruption_probability: float = Field(ge=0.0, le=1.0)
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    summary: str


class RerouteRequest(BaseModel):
    origin_port: str = "Persian Gulf (Ras Tanura)"
    destination_port: str = "Mumbai Port (Jawaharlal Nehru)"
    commodity: str = "Crude Oil"
    volume_barrels: int = 1_000_000
    vessel_type: Optional[str] = "VLCC (Very Large Crude Carrier)"
    intel_input: Optional[str] = None
    triggering_alert_id: Optional[str] = None


class RouteSegment(BaseModel):
    from_node: str
    to_node: str
    distance_nm: float
    estimated_delay_hours: float
    disruption_probability: float


class AlternativeRoute(BaseModel):
    route_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    original_path: List[str]
    rerouted_path: List[str]
    segments: List[RouteSegment]
    total_distance_nm: float
    total_delay_hours: float
    cost_delta_usd: float
    risk_score: float = Field(ge=0.0, le=1.0)


class PurchaseOrder(BaseModel):
    po_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    supplier: str
    commodity: str
    volume_barrels: int
    unit_price_usd: float
    total_value_usd: float
    incoterms: str
    delivery_window: str
    drafted_by_agent: str = "Procurement Action Agent"
    status: str = "PENDING_APPROVAL"


class NerTag(BaseModel):
    label: str
    tone: str


class RerouteResponse(BaseModel):
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: str
    baseline_risk_score: float = 8.7
    ner_tags: List[NerTag] = []
    alternative_route: AlternativeRoute
    purchase_order: PurchaseOrder
    manifest_markdown: Optional[str] = None
    agent_trace: List[str]


# ---------------------------------------------------------------------------
# In-memory mock data (swap for Neo4j / risk-engine reads later)
# ---------------------------------------------------------------------------

NEO4J_URI = os.environ.get("NEO4J_URI", "")
NEO4J_USER = os.environ.get("NEO4J_USER", "")
NEO4J_PASSWORD = os.environ.get("NEO4J_PASSWORD", "")

def fetch_live_alerts() -> List[ThreatAlert]:
    alerts = []
    try:
        driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        with driver.session() as session:
            result = session.run("MATCH (t:ThreatAlert) RETURN t ORDER BY t.timestamp DESC LIMIT 10")
            for record in result:
                node = record["t"]
                alerts.append(ThreatAlert(
                    id=node.get("id", str(uuid.uuid4())),
                    headline=node.get("headline", "Threat Alert"),
                    source=node.get("source", "System"),
                    entity_type=node.get("entity_type", EntityType.CHOKEPOINT),
                    entity_name=node.get("entity_name", "Bab-el-Mandeb"),
                    location=node.get("location", "12.5,43.4"),
                    risk_level=node.get("risk_level", RiskLevel.HIGH),
                    disruption_probability=node.get("disruption_probability", 0.87),
                    summary=node.get("summary", "")
                ))
        driver.close()
    except Exception as e:
        print(f"Neo4j connection standby: {e}")

    if not alerts:
        alerts = [
            ThreatAlert(
                id="alert-001",
                headline="Naval Blockade Reported at Bab-el-Mandeb",
                source="GEO-INTEL-FEED",
                entity_type=EntityType.CHOKEPOINT,
                entity_name="Bab-el-Mandeb",
                location="12.5,43.4",
                risk_level=RiskLevel.CRITICAL,
                disruption_probability=0.87,
                summary="BREAKING: Naval blockade reported in Bab-el-Mandeb chokepoint. Multiple crude tankers rerouted. Regional escalation likely within 72 hours."
            ),
            ThreatAlert(
                id="alert-002",
                headline="Armed Patrol Activity near Hormuz",
                source="AIS-MONITOR",
                entity_type=EntityType.MILITARY_VESSEL,
                entity_name="Strait of Hormuz",
                location="26.5,56.2",
                risk_level=RiskLevel.HIGH,
                disruption_probability=0.62,
                summary="Increased naval maneuvers near Hormuz corridor impacting commercial transit times."
            )
        ]
    return alerts


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/api/health")
def health_check() -> dict:
    return {"status": "ok", "service": "geoshield-command-center-api"}


@app.get("/api/alerts", response_model=List[ThreatAlert])
def get_alerts() -> List[ThreatAlert]:
    return fetch_live_alerts()


@app.get("/api/alerts/{alert_id}", response_model=ThreatAlert)
def get_alert(alert_id: str) -> ThreatAlert:
    live_alerts = fetch_live_alerts()
    for alert in live_alerts:
        if alert.id == alert_id:
            return alert
    raise HTTPException(status_code=404, detail="Alert not found")


@app.post("/api/simulate-reroute", response_model=RerouteResponse)
def simulate_reroute(payload: RerouteRequest) -> RerouteResponse:
    threats = []
    live_alerts = fetch_live_alerts()
    if payload.triggering_alert_id:
        matched = [a for a in live_alerts if a.id == payload.triggering_alert_id]
        if matched:
            threats = matched
    if not threats:
        threats = live_alerts

    raw_threat_data = [
        {
            "entity_name": t.entity_name,
            "entity_type": t.entity_type.value,
            "location": t.location,
            "risk_level": t.risk_level.value,
            "disruption_probability": t.disruption_probability,
            "summary": t.summary,
        }
        for t in threats
    ]

    # If the user provided custom intel, synthesize a threat entry from it
    # so the agents analyse the actual user input, not just the static fallback.
    if payload.intel_input and payload.intel_input.strip():
        intel_lower = payload.intel_input.lower()
        # Detect chokepoint from text
        if "hormuz" in intel_lower:
            chokepoint = "Strait of Hormuz"
            loc = "26.5,56.2"
        elif "suez" in intel_lower:
            chokepoint = "Suez Canal"
            loc = "30.0,32.5"
        elif "malacca" in intel_lower:
            chokepoint = "Strait of Malacca"
            loc = "2.5,101.2"
        elif "bab" in intel_lower or "mandeb" in intel_lower:
            chokepoint = "Bab-el-Mandeb"
            loc = "12.5,43.4"
        elif "cape" in intel_lower or "good hope" in intel_lower:
            chokepoint = "Cape of Good Hope"
            loc = "-34.3,18.5"
        elif "aden" in intel_lower or "gulf of aden" in intel_lower:
            chokepoint = "Gulf of Aden"
            loc = "12.0,45.0"
        else:
            # Use first word as location guess or keep existing
            chokepoint = threats[0].entity_name if threats else "Maritime Corridor"
            loc = threats[0].location if threats else "0.0,0.0"

        # Detect risk level from keywords
        if any(w in intel_lower for w in ["critical", "imminent", "blockade", "seized", "hijack"]):
            risk_level = "CRITICAL"
            disruption_prob = 0.88
        elif any(w in intel_lower for w in ["high", "attack", "strike", "armed", "escalation"]):
            risk_level = "HIGH"
            disruption_prob = 0.72
        elif any(w in intel_lower for w in ["moderate", "patrol", "increased", "surveillance"]):
            risk_level = "MEDIUM"
            disruption_prob = 0.5
        else:
            risk_level = "HIGH"
            disruption_prob = 0.65

        intel_threat = {
            "entity_name": chokepoint,
            "entity_type": "CHOKEPOINT",
            "location": loc,
            "risk_level": risk_level,
            "disruption_probability": disruption_prob,
            "summary": payload.intel_input,
        }
        # Prepend: intel_input threat takes priority over static fallback
        raw_threat_data = [intel_threat] + raw_threat_data

    workflow_result = run_workflow(
        origin_port=payload.origin_port,
        destination_port=payload.destination_port,
        commodity=payload.commodity,
        volume_barrels=payload.volume_barrels,
        raw_threat_data=raw_threat_data,
        vessel_type=payload.vessel_type,
        intel_input=payload.intel_input,
    )

    selected = workflow_result.get("selected_route") or {}
    rerouted_path = selected.get("path", [payload.origin_port, "Cape of Good Hope", payload.destination_port])
    original_path = [payload.origin_port, "Bab-el-Mandeb", "Suez Canal", payload.destination_port]

    segments = [
        RouteSegment(
            from_node=rerouted_path[i],
            to_node=rerouted_path[i + 1],
            distance_nm=round(random.uniform(800, 3500), 1),
            estimated_delay_hours=round(random.uniform(4, 96), 1),
            disruption_probability=round(random.uniform(0.05, 0.4), 2),
        )
        for i in range(len(rerouted_path) - 1)
    ]

    alt_route = AlternativeRoute(
        original_path=original_path,
        rerouted_path=rerouted_path,
        segments=segments,
        total_distance_nm=selected.get("total_distance_nm", 9800.0),
        total_delay_hours=selected.get("total_delay_hours", 336.0),
        cost_delta_usd=selected.get("cost_delta_usd", 2200000.0),
        risk_score=selected.get("risk_score", 0.2),
    )

    po_draft = workflow_result.get("purchase_order") or {}
    purchase_order = PurchaseOrder(
        po_id=po_draft.get("po_id") or str(uuid.uuid4()),
        supplier=po_draft.get("supplier", "Alt. Gulf Supplier Consortium"),
        commodity=po_draft.get("commodity", payload.commodity),
        volume_barrels=po_draft.get("volume_barrels", payload.volume_barrels),
        unit_price_usd=po_draft.get("unit_price_usd", 85.0),
        total_value_usd=po_draft.get("total_value_usd", 85000000.0),
        incoterms=po_draft.get("incoterms", "CIF"),
        delivery_window=po_draft.get("delivery_window", "14-18 days from PO acceptance"),
        status=po_draft.get("status", "PENDING_APPROVAL"),
    )

    ner_tags_data = workflow_result.get("ner_tags", [
        {"label": "THREAT: Naval Blockade", "tone": "danger"},
        {"label": "LOCATION: Bab-el-Mandeb", "tone": "danger"},
        {"label": "ACTOR: Non-State Militia", "tone": "amber"},
        {"label": f"ASSET: {payload.commodity}", "tone": "cyan"},
        {"label": "TIMEFRAME: 72h", "tone": "cyan"},
    ])

    return RerouteResponse(
        status="COMPLETED",
        baseline_risk_score=workflow_result.get("baseline_risk_score", 8.7),
        ner_tags=[NerTag(label=t["label"], tone=t["tone"]) for t in ner_tags_data],
        alternative_route=alt_route,
        purchase_order=purchase_order,
        manifest_markdown=workflow_result.get("manifest_markdown") or "",
        agent_trace=workflow_result.get("agent_trace", []),
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

