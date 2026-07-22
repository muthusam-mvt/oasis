"""
data_pipeline/ner_train.py
──────────────────────────
Trains a custom spaCy Named Entity Recognition (NER) model for
maritime geopolitical text, targeting four domain-specific entity types:

  CHOKEPOINT      — strategic maritime passages (Strait of Hormuz, etc.)
  MILITARY_VESSEL — named military/commercial tanker vessels
  ATTACK_TYPE     — types of hostile actions (drone strike, piracy, etc.)
  COMMODITY       — energy commodities (crude oil, LNG, etc.)

The script:
  1. Generates a synthetic annotated training corpus.
  2. Converts it to spaCy's binary DocBin format.
  3. Creates a spaCy training config.
  4. Runs spaCy training and saves the model to models/ner_maritime/.
"""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
from pathlib import Path

import spacy
from spacy.tokens import DocBin
from spacy.training import Example
from loguru import logger
from tqdm import tqdm

# ─── Paths ────────────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).resolve().parent.parent
DATASETS_DIR = BASE_DIR / "data_pipeline" / "datasets"
MODEL_DIR = BASE_DIR / "data_pipeline" / "models" / "ner_v1"

DATASETS_DIR.mkdir(parents=True, exist_ok=True)
MODEL_DIR.mkdir(parents=True, exist_ok=True)

# ─── Entity Vocabulary ────────────────────────────────────────────────────────

ENTITY_VOCAB = {
    "CHOKEPOINT": [
        "Strait of Hormuz", "Bab-el-Mandeb", "Suez Canal",
        "Strait of Malacca", "Cape of Good Hope", "Strait of Gibraltar",
        "Persian Gulf", "Gulf of Aden", "Red Sea",
        "Gulf of Oman", "Arabian Sea", "Indian Ocean corridor",
    ],
    "MILITARY_VESSEL": [
        "MT Aframax Eagle", "VLCC Fortune Star", "Suezmax Odyssey",
        "MV Gulf Carrier", "MT Indian Ocean", "VLCC Rashidiya",
        "MT Basra Spirit", "MV Hormuz Dawn", "USS Abraham Lincoln",
        "INS Vikramaditya", "IRGC patrol boat", "HSV Swift",
        "MT MERCER STREET", "MT Pacific Zircon",
    ],
    "ATTACK_TYPE": [
        "drone strike", "missile attack", "naval mine detonation",
        "piracy attempt", "Houthi rocket barrage", "naval blockade",
        "suspicious vessel shadowing", "communications jamming",
        "limpet mine attack", "rocket-propelled grenade attack",
        "armed boarding", "hijacking", "sabotage",
    ],
    "COMMODITY": [
        "crude oil", "LNG", "refined petroleum",
        "heavy fuel oil", "naphtha", "jet fuel",
        "diesel", "Brent crude", "Arab Light", "ESPO crude",
    ],
}

# ─── Sentence Templates ────────────────────────────────────────────────────────

SENTENCE_PATTERNS = [
    "A {ATTACK_TYPE} near the {CHOKEPOINT} targeted {MILITARY_VESSEL} carrying {COMMODITY}.",
    "{MILITARY_VESSEL} was attacked with a {ATTACK_TYPE} while transiting the {CHOKEPOINT}.",
    "Authorities confirmed a {ATTACK_TYPE} involving {MILITARY_VESSEL} in the {CHOKEPOINT} region.",
    "The {ATTACK_TYPE} disrupted shipments of {COMMODITY} through the {CHOKEPOINT}.",
    "{COMMODITY} exports were halted after a {ATTACK_TYPE} near the {CHOKEPOINT}.",
    "A {ATTACK_TYPE} has raised insurance premiums for {COMMODITY} tankers near {CHOKEPOINT}.",
    "Following the {ATTACK_TYPE}, {MILITARY_VESSEL} diverted away from the {CHOKEPOINT}.",
    "Security forces responded to a {ATTACK_TYPE} targeting {MILITARY_VESSEL} at {CHOKEPOINT}.",
    "{MILITARY_VESSEL} reported a {ATTACK_TYPE} while carrying {COMMODITY} through {CHOKEPOINT}.",
    "The {CHOKEPOINT} remains under threat after a {ATTACK_TYPE}; {COMMODITY} flows affected.",
    "Indian refiners importing {COMMODITY} via the {CHOKEPOINT} are monitoring the {ATTACK_TYPE} closely.",
    "After the {ATTACK_TYPE} on {MILITARY_VESSEL}, Lloyd's raised war-risk premiums in the {CHOKEPOINT}.",
    "A {MILITARY_VESSEL} carrying {COMMODITY} escaped a {ATTACK_TYPE} in the {CHOKEPOINT} today.",
    "Satellite imagery confirms a {ATTACK_TYPE} near the {CHOKEPOINT} affecting {MILITARY_VESSEL}.",
    "Regional navies deployed after {ATTACK_TYPE} reports near {CHOKEPOINT} threatened {COMMODITY} supplies.",
]


def _find_span(text: str, entity_text: str) -> tuple[int, int] | None:
    """Find the character span of entity_text in text."""
    start = text.find(entity_text)
    if start == -1:
        return None
    return (start, start + len(entity_text))


def generate_training_data(n_samples: int = 600) -> list[tuple[str, dict]]:
    """
    Generate synthetic annotated training samples.

    Returns:
        List of (text, {"entities": [(start, end, label), ...]}) tuples.
    """
    data: list[tuple[str, dict]] = []

    for _ in range(n_samples):
        pattern = random.choice(SENTENCE_PATTERNS)
        # Pick random entities for each slot
        slot_map: dict[str, str] = {}
        entities: list[tuple[int, int, str]] = []

        # Render text with random entity values
        text = pattern
        for label in ["CHOKEPOINT", "MILITARY_VESSEL", "ATTACK_TYPE", "COMMODITY"]:
            if f"{{{label}}}" in text:
                entity_value = random.choice(ENTITY_VOCAB[label])
                slot_map[label] = entity_value
                text = text.replace(f"{{{label}}}", entity_value, 1)

        # Find spans after rendering
        valid = True
        for label, entity_value in slot_map.items():
            span = _find_span(text, entity_value)
            if span is None:
                valid = False
                break
            entities.append((span[0], span[1], label))

        if valid and entities:
            data.append((text, {"entities": entities}))

    logger.info(f"[NER Train] Generated {len(data)} training samples.")
    return data


def build_docbin(data: list[tuple[str, dict]], nlp: spacy.Language) -> DocBin:
    """Convert annotated data to spaCy DocBin format."""
    db = DocBin()
    skipped = 0

    for text, annotations in tqdm(data, desc="Building DocBin"):
        doc = nlp.make_doc(text)
        ents = []
        for start, end, label in annotations["entities"]:
            span = doc.char_span(start, end, label=label)
            if span is not None:
                ents.append(span)
            else:
                skipped += 1
        doc.ents = ents
        db.add(doc)

    if skipped:
        logger.warning(f"[NER Train] Skipped {skipped} misaligned spans.")
    return db


def create_spacy_config(output_dir: Path) -> Path:
    """Write a minimal spaCy training config file."""
    config_path = output_dir / "config.cfg"
    config_content = """
[paths]
train = null
dev = null
vectors = null
init_tok2vec = null

[system]
gpu_allocator = null
seed = 42

[nlp]
lang = "en"
pipeline = ["tok2vec","ner"]
batch_size = 128

[components]

[components.tok2vec]
factory = "tok2vec"

[components.tok2vec.model]
@architectures = "spacy.Tok2Vec.v2"

[components.tok2vec.model.embed]
@architectures = "spacy.MultiHashEmbed.v2"
width = ${components.tok2vec.model.encode.width}
attrs = ["NORM","LOWER","PREFIX","SUFFIX","SHAPE"]
rows = [5000,2500,1000,2500,2500]
include_static_vectors = false

[components.tok2vec.model.encode]
@architectures = "spacy.MaxoutWindowEncoder.v2"
width = 96
depth = 4
window_size = 1
maxout_pieces = 3

[components.ner]
factory = "ner"
moves = null
update_with_oracle_cut_size = 100

[components.ner.model]
@architectures = "spacy.TransitionBasedParser.v2"
state_type = "ner"
extra_state_tokens = false
hidden_width = 64
maxout_pieces = 2
use_upper = true
nO = null

[components.ner.model.tok2vec]
@ref = "components.tok2vec.model"

[corpora]

[corpora.train]
@readers = "spacy.Corpus.v1"
path = ${paths.train}
max_length = 0

[corpora.dev]
@readers = "spacy.Corpus.v1"
path = ${paths.dev}
max_length = 0

[training]
dev_corpus = "corpora.dev"
train_corpus = "corpora.train"
seed = ${system.seed}
gpu_allocator = ${system.gpu_allocator}
dropout = 0.1
accumulate_gradient = 1
patience = 1600
max_steps = 20000
eval_frequency = 200
frozen_components = []
annotating_components = []
before_to_disk = null
before_update = null

[training.batcher]
@batchers = "spacy.batch_by_words.v1"
discard_oversize = false
tolerance = 0.2
get_length = null

[training.batcher.size]
@schedules = "compounding.v1"
start = 100
stop = 1000
compound = 1.001

[training.logger]
@loggers = "spacy.ConsoleLogger.v1"
progress_bar = false

[training.optimizer]
@optimizers = "Adam.v1"
beta1 = 0.9
beta2 = 0.999
L2_is_weight_decay = true
L2 = 0.01
grad_clip = 1.0
use_averages = false
eps = 0.00000001
learn_rate = 0.001

[training.score_weights]
ents_f = 1.0
ents_p = 0.0
ents_r = 0.0
ents_per_type = null

[pretraining]

[initialize]
vectors = ${paths.vectors}
init_tok2vec = ${paths.init_tok2vec}
vocab_data = null
lookups = null
before_init = null
after_init = null

[initialize.components]

[initialize.tokenizer]
"""
    config_path.write_text(config_content.strip())
    return config_path


def train_ner_model(n_samples: int = 600, n_epochs: int = 30):
    """
    Full training pipeline:
      1. Generate synthetic annotated data.
      2. Build DocBin train/dev splits.
      3. Run spaCy training.
      4. Save model.
    """
    logger.info("─── O.A.S.I.S. Custom NER Training ───")

    # Load blank English model as base
    nlp = spacy.blank("en")

    # Add entity labels
    ner = nlp.add_pipe("ner")
    for label in ENTITY_VOCAB:
        ner.add_label(label)

    # Generate data
    all_data = generate_training_data(n_samples)
    random.shuffle(all_data)

    split = int(len(all_data) * 0.85)
    train_data = all_data[:split]
    dev_data = all_data[split:]

    # Save DocBin files
    train_db = build_docbin(train_data, nlp)
    dev_db = build_docbin(dev_data, nlp)

    train_path = DATASETS_DIR / "train.spacy"
    dev_path = DATASETS_DIR / "dev.spacy"
    train_db.to_disk(train_path)
    dev_db.to_disk(dev_path)
    logger.info(f"[NER Train] Saved train ({len(train_data)}) and dev ({len(dev_data)}) sets.")

    # Save raw JSON for inspection
    raw_json_path = DATASETS_DIR / "training_samples.json"
    with open(raw_json_path, "w") as f:
        json.dump(all_data[:50], f, indent=2)

    # ── Train using Python API (no subprocess needed) ───────────────────────
    logger.info("[NER Train] Starting spaCy training via Python API...")

    nlp_train = spacy.blank("en")
    ner_pipe = nlp_train.add_pipe("ner")
    for label in ENTITY_VOCAB:
        ner_pipe.add_label(label)

    # Initialize and train
    optimizer = nlp_train.initialize()
    best_score = 0.0

    for epoch in range(n_epochs):
        random.shuffle(train_data)
        losses: dict = {}
        examples = []

        for text, annotations in train_data:
            doc = nlp_train.make_doc(text)
            example = Example.from_dict(doc, annotations)
            examples.append(example)

        # Train in batches
        batch_size = 32
        for i in range(0, len(examples), batch_size):
            batch = examples[i:i + batch_size]
            nlp_train.update(batch, drop=0.2, losses=losses, sgd=optimizer)

        # Evaluate on dev set
        dev_examples = []
        for text, annotations in dev_data:
            doc = nlp_train.make_doc(text)
            dev_examples.append(Example.from_dict(doc, annotations))

        scores = nlp_train.evaluate(dev_examples)
        f1 = scores.get("ents_f", 0.0)

        if epoch % 5 == 0 or epoch == n_epochs - 1:
            logger.info(
                f"[NER Train] Epoch {epoch+1:3d}/{n_epochs} | "
                f"Loss: {losses.get('ner', 0):.4f} | "
                f"Dev F1: {f1:.4f}"
            )

        if f1 > best_score:
            best_score = f1
            nlp_train.to_disk(MODEL_DIR)

    logger.success(
        f"[NER Train] Training complete. Best Dev F1: {best_score:.4f}. "
        f"Model saved to: {MODEL_DIR}"
    )

    # Save training metadata
    meta = {
        "entity_labels": list(ENTITY_VOCAB.keys()),
        "n_train": len(train_data),
        "n_dev": len(dev_data),
        "best_f1": best_score,
        "model_path": str(MODEL_DIR),
    }
    with open(MODEL_DIR / "training_meta.json", "w") as f:
        json.dump(meta, f, indent=2)


if __name__ == "__main__":
    train_ner_model(n_samples=800, n_epochs=40)
