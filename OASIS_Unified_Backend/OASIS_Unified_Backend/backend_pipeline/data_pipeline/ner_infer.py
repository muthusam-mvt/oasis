"""
data_pipeline/ner_infer.py
──────────────────────────
Loads the trained custom NER model and runs inference on incoming articles.

Extracts:
  - CHOKEPOINT entities
  - MILITARY_VESSEL entities
  - ATTACK_TYPE entities
  - COMMODITY entities

Also infers implicit relationships from co-occurrence:
  - (MILITARY_VESSEL)-[PASSES_THROUGH]->(CHOKEPOINT)
  - (ATTACK_TYPE)-[TARGETS]->(MILITARY_VESSEL | CHOKEPOINT)
  - (MILITARY_VESSEL)-[TRANSPORTS]->(COMMODITY)

Falls back to rule-based keyword extraction if the trained model is not found.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import spacy
from loguru import logger

# ─── Paths ────────────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "data_pipeline" / "models" / "ner_v1"

# ─── Fallback keyword lists (if model not trained yet) ────────────────────────

KEYWORD_FALLBACK = {
    "CHOKEPOINT": [
        "strait of hormuz", "bab-el-mandeb", "suez canal",
        "strait of malacca", "cape of good hope", "strait of gibraltar",
        "persian gulf", "gulf of aden", "red sea", "gulf of oman",
        "arabian sea",
    ],
    "MILITARY_VESSEL": [
        "mt aframax eagle", "vlcc fortune star", "suezmax odyssey",
        "mv gulf carrier", "mt indian ocean", "vlcc rashidiya",
        "mt basra spirit", "mv hormuz dawn", "uss abraham lincoln",
        "ins vikramaditya", "irgc patrol boat", "mt mercer street",
        "mt pacific zircon",
    ],
    "ATTACK_TYPE": [
        "drone strike", "missile attack", "naval mine", "mine detonation",
        "piracy", "piracy attempt", "houthi rocket", "rocket barrage",
        "naval blockade", "blockade", "communications jamming",
        "limpet mine", "armed boarding", "hijacking", "sabotage",
        "rocket-propelled grenade", "rpg attack",
    ],
    "COMMODITY": [
        "crude oil", "lng", "liquefied natural gas", "refined petroleum",
        "heavy fuel oil", "naphtha", "jet fuel", "diesel",
        "brent crude", "arab light", "espo crude",
    ],
}


class MariTimeNER:
    """
    Maritime Named Entity Recognizer.

    Tries to load the trained custom model; falls back to rule-based
    keyword matching if the model has not been trained yet.
    """

    def __init__(self):
        self.model_loaded = False
        self.nlp: Optional[spacy.Language] = None
        self._load_model()

    def _load_model(self):
        if MODEL_DIR.exists() and (MODEL_DIR / "config.cfg").exists():
            try:
                self.nlp = spacy.load(str(MODEL_DIR))
                self.model_loaded = True
                logger.info(f"[NER Infer] Loaded custom NER model from {MODEL_DIR}")
            except Exception as exc:
                logger.warning(f"[NER Infer] Could not load custom model: {exc}. Using fallback.")
        else:
            logger.info("[NER Infer] Custom model not found — using rule-based keyword fallback.")

    def _extract_with_model(self, text: str) -> dict[str, list[str]]:
        """Use the spaCy trained model for NER."""
        doc = self.nlp(text)
        results: dict[str, list[str]] = {label: [] for label in KEYWORD_FALLBACK}
        for ent in doc.ents:
            if ent.label_ in results:
                results[ent.label_].append(ent.text.strip())
        return results

    def _extract_with_fallback(self, text: str) -> dict[str, list[str]]:
        """Rule-based keyword matching fallback."""
        text_lower = text.lower()
        results: dict[str, list[str]] = {label: [] for label in KEYWORD_FALLBACK}
        for label, keywords in KEYWORD_FALLBACK.items():
            for kw in keywords:
                if kw in text_lower:
                    # Find original cased version
                    pattern = re.compile(re.escape(kw), re.IGNORECASE)
                    for match in pattern.finditer(text):
                        results[label].append(match.group())
                        break  # one match per keyword
        return results

    def extract(self, text: str) -> dict[str, list[str]]:
        """
        Extract maritime entities from text.

        Returns:
            Dict with keys CHOKEPOINT, MILITARY_VESSEL, ATTACK_TYPE, COMMODITY,
            each mapped to a list of extracted entity strings.
        """
        if self.model_loaded and self.nlp:
            return self._extract_with_model(text)
        return self._extract_with_fallback(text)

    def extract_relations(self, entities: dict[str, list[str]]) -> list[dict]:
        """
        Infer implicit relationships from co-occurring entities.

        Returns:
            List of relation dicts: {source, relation, target, confidence}
        """
        relations = []

        # VESSEL -[PASSES_THROUGH]-> CHOKEPOINT
        for vessel in entities.get("MILITARY_VESSEL", []):
            for chokepoint in entities.get("CHOKEPOINT", []):
                relations.append({
                    "source": vessel,
                    "source_type": "MILITARY_VESSEL",
                    "relation": "PASSES_THROUGH",
                    "target": chokepoint,
                    "target_type": "CHOKEPOINT",
                    "confidence": 0.80,
                })

        # ATTACK_TYPE -[ATTACKS]-> CHOKEPOINT
        for attack in entities.get("ATTACK_TYPE", []):
            for chokepoint in entities.get("CHOKEPOINT", []):
                relations.append({
                    "source": attack,
                    "source_type": "ATTACK_TYPE",
                    "relation": "ATTACKS",
                    "target": chokepoint,
                    "target_type": "CHOKEPOINT",
                    "confidence": 0.85,
                })

        # ATTACK_TYPE -[TARGETS]-> MILITARY_VESSEL
        for attack in entities.get("ATTACK_TYPE", []):
            for vessel in entities.get("MILITARY_VESSEL", []):
                relations.append({
                    "source": attack,
                    "source_type": "ATTACK_TYPE",
                    "relation": "TARGETS",
                    "target": vessel,
                    "target_type": "MILITARY_VESSEL",
                    "confidence": 0.75,
                })

        # MILITARY_VESSEL -[TRANSPORTS]-> COMMODITY
        for vessel in entities.get("MILITARY_VESSEL", []):
            for commodity in entities.get("COMMODITY", []):
                relations.append({
                    "source": vessel,
                    "source_type": "MILITARY_VESSEL",
                    "relation": "TRANSPORTS",
                    "target": commodity,
                    "target_type": "COMMODITY",
                    "confidence": 0.70,
                })

        return relations

    def process_article(self, article: dict) -> dict:
        """
        Run full NER + relation extraction on a single article dict.

        Returns:
            Enriched article dict with 'entities' and 'relations' keys added.
        """
        text = f"{article.get('title', '')} {article.get('text', '')}"
        entities = self.extract(text)
        relations = self.extract_relations(entities)

        # Deduplicate entities
        for key in entities:
            entities[key] = list(set(entities[key]))

        article["entities"] = entities
        article["relations"] = relations

        entity_count = sum(len(v) for v in entities.values())
        logger.debug(
            f"[NER Infer] Article '{article.get('title', '')[:50]}' → "
            f"{entity_count} entities, {len(relations)} relations"
        )
        return article

    def process_batch(self, articles: list[dict]) -> list[dict]:
        """Process a batch of articles."""
        enriched = []
        for art in articles:
            enriched.append(self.process_article(art))
        logger.info(f"[NER Infer] Processed {len(articles)} articles.")
        return enriched


# ─── Module-level singleton ────────────────────────────────────────────────────

_ner_instance: Optional[MariTimeNER] = None


def get_ner() -> MariTimeNER:
    """Return the module-level singleton NER instance."""
    global _ner_instance
    if _ner_instance is None:
        _ner_instance = MariTimeNER()
    return _ner_instance


if __name__ == "__main__":
    ner = get_ner()

    test_text = (
        "A drone strike near the Strait of Hormuz targeted MT Aframax Eagle, "
        "which was transporting crude oil from the Persian Gulf to Mumbai. "
        "Houthi rebels claimed responsibility."
    )

    entities = ner.extract(test_text)
    relations = ner.extract_relations(entities)

    print("\n─── Entities ─────────────────────────────────")
    for label, vals in entities.items():
        if vals:
            print(f"  {label:20s}: {vals}")

    print("\n─── Relations ────────────────────────────────")
    for rel in relations:
        print(f"  ({rel['source']}) --[{rel['relation']}]--> ({rel['target']})")
