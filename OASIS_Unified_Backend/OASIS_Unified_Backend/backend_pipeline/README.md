# O.A.S.I.S Data Pipeline

This repository contains the data pipeline components for O.A.S.I.S (Operational AI System for Intelligent Shipping).

## Entity & Relationship Schema

### Entity Types
- `CHOKEPOINT`: Strategic maritime passages (e.g., Strait of Hormuz, Bab-el-Mandeb).
- `MILITARY_VESSEL`: Named military or commercial vessels (e.g., MT Aframax Eagle).
- `ATTACK_TYPE`: Types of hostile actions (e.g., drone strike, piracy attempt).
- `COMMODITY`: Energy commodities (e.g., crude oil, LNG).
- `PORT`: Major ports.
- `COUNTRY`: Nations involved.
- `ORG`: Organizations or rebel groups.

### Relationship Types
- `ATTACKS` (Actor/Org → Chokepoint/Route/Vessel)
- `PASSES_THROUGH` (Vessel/Commodity → Chokepoint)
- `THREATENS` (Event/Attack_Type → Route/Chokepoint)

## Output Contract (Cypher Queries)

Downstream teams (Risk Engine and Agents) can use the following queries to pull data:

**1. Find all events touching a specific chokepoint in the last 24h:**
```cypher
MATCH (e:Event)-[:THREATENS]->(c:CHOKEPOINT {name: 'Strait of Hormuz'})
WHERE e.timestamp >= datetime() - duration('P1D')
RETURN e.text, e.confidence, e.source_url
```

**2. Find all vessels currently passing through a threatened chokepoint:**
```cypher
MATCH (v:MILITARY_VESSEL)-[:PASSES_THROUGH]->(c:CHOKEPOINT)<-[:THREATENS]-(e:Event)
RETURN v.name, c.name, e.text
```
