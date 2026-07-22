"""
data_pipeline/feeds.py
─────────────────────
RSS / News ingestion layer for Project O.A.S.I.S.

Provides two modes:
  1. Live mode  — polls real RSS feeds on a schedule via APScheduler.
  2. Simulated  — generates realistic synthetic maritime security articles
                  for demo / offline usage (no API key required).
"""

from __future__ import annotations

import os
import random
import time
import uuid
from datetime import datetime, timezone
from typing import Generator

import feedparser
import requests
from dotenv import load_dotenv
from loguru import logger

load_dotenv()

# ─── Configuration ────────────────────────────────────────────────────────────

NEWS_API_KEY = os.getenv("NEWS_API_KEY", "")
FEED_POLL_INTERVAL = int(os.getenv("FEED_POLL_INTERVAL_SECONDS", "300"))

RSS_FEEDS = [
    "https://feeds.reuters.com/reuters/businessNews",
    "https://www.maritime-executive.com/rss",
    "https://gcaptain.com/feed/",
    "https://www.tankeroperator.com/rss.aspx",
    "https://breakingdefense.com/feed/",
]

# ─── Synthetic Data Templates ─────────────────────────────────────────────────

CHOKEPOINTS = [
    "Strait of Hormuz", "Bab-el-Mandeb", "Suez Canal",
    "Strait of Malacca", "Cape of Good Hope", "Strait of Gibraltar",
]
VESSELS = [
    "MT Aframax Eagle", "VLCC Fortune Star", "Suezmax Odyssey",
    "MV Gulf Carrier", "MT Indian Ocean", "VLCC Rashidiya",
    "MT Basra Spirit", "MV Hormuz Dawn",
]
ATTACK_TYPES = [
    "drone strike", "missile attack", "naval mine detonation",
    "piracy attempt", "Houthi rocket barrage", "naval blockade",
    "suspicious vessel shadowing", "communications jamming",
]
COMMODITIES = ["crude oil", "LNG", "refined petroleum", "heavy fuel oil"]
REBEL_GROUPS = [
    "Houthi rebels", "IRGC naval units", "unidentified armed group",
    "Somali pirates", "militia forces",
]
COUNTRIES = ["Yemen", "Iran", "Somalia", "Oman", "Saudi Arabia", "UAE"]

ARTICLE_TEMPLATES = [
    (
        "{group} carried out a {attack} targeting {vessel} near the {chokepoint}. "
        "The vessel was transporting {commodity} from the Persian Gulf to India. "
        "Regional security forces are on high alert following the incident."
    ),
    (
        "A {attack} has disrupted shipping traffic through the {chokepoint}. "
        "{group} claimed responsibility. The incident affects tankers carrying "
        "{commodity}, with several vessels diverting to alternative routes."
    ),
    (
        "Intelligence reports indicate heightened {group} activity near the {chokepoint}. "
        "A {attack} was reported involving {vessel}. Indian refiners relying on "
        "{commodity} imports through this corridor are monitoring developments closely."
    ),
    (
        "{vessel} reported a {attack} while transiting the {chokepoint}. "
        "The cargo of {commodity} bound for Indian ports is now at risk. "
        "{group} have been active in this region for the past 72 hours."
    ),
    (
        "Breaking: {group} launch {attack} near {chokepoint}, threatening global "
        "{commodity} flows. {vessel} among ships ordered to hold position. "
        "Lloyd's War Risk premium has risen sharply for this corridor."
    ),
]

LOW_RISK_TEMPLATES = [
    (
        "Indian refineries confirm robust inventory levels as {commodity} imports "
        "from the Gulf remain steady despite regional tensions near {chokepoint}."
    ),
    (
        "Shipping traffic through {chokepoint} operating normally as naval escorts "
        "accompany {vessel} carrying {commodity} to Asian markets."
    ),
    (
        "BIMCO reports stable freight rates for {commodity} tankers on the "
        "Middle East-India corridor despite isolated {attack} reports."
    ),
]


def generate_synthetic_article(high_risk: bool = True) -> dict:
    """Generate a single synthetic news article for demo/training purposes."""
    chokepoint = random.choice(CHOKEPOINTS)
    vessel = random.choice(VESSELS)
    attack = random.choice(ATTACK_TYPES)
    commodity = random.choice(COMMODITIES)
    group = random.choice(REBEL_GROUPS)

    if high_risk:
        template = random.choice(ARTICLE_TEMPLATES)
        severity = round(random.uniform(0.6, 1.0), 2)
    else:
        template = random.choice(LOW_RISK_TEMPLATES)
        severity = round(random.uniform(0.1, 0.45), 2)

    text = template.format(
        group=group, attack=attack, vessel=vessel,
        chokepoint=chokepoint, commodity=commodity,
    )

    return {
        "id": str(uuid.uuid4()),
        "title": f"Security Alert: {attack.title()} near {chokepoint}",
        "text": text,
        "source": "OASIS Synthetic Feed",
        "url": f"https://oasis-demo.internal/articles/{uuid.uuid4().hex[:8]}",
        "published": datetime.now(timezone.utc).isoformat(),
        "simulated": True,
        "estimated_severity": severity,
        "metadata": {
            "chokepoint": chokepoint,
            "vessel": vessel,
            "commodity": commodity,
            "attack_type": attack,
            "actor": group,
        },
    }


def simulate_feed(
    n_articles: int = 10,
    high_risk_ratio: float = 0.6,
) -> list[dict]:
    """
    Generate a batch of synthetic articles.

    Args:
        n_articles:      Total articles to generate.
        high_risk_ratio: Fraction of articles that describe high-severity events.

    Returns:
        List of article dicts.
    """
    articles = []
    n_high = int(n_articles * high_risk_ratio)
    for i in range(n_articles):
        articles.append(generate_synthetic_article(high_risk=(i < n_high)))
    random.shuffle(articles)
    logger.info(f"[Feeds] Generated {n_articles} synthetic articles ({n_high} high-risk).")
    return articles


# ─── Live RSS Polling ─────────────────────────────────────────────────────────

def parse_rss_feed(url: str) -> list[dict]:
    """Fetch and parse a single RSS feed URL."""
    articles = []
    try:
        feed = feedparser.parse(url)
        for entry in feed.entries[:10]:  # cap at 10 per feed
            text = entry.get("summary", "") or entry.get("description", "")
            articles.append({
                "id": str(uuid.uuid4()),
                "title": entry.get("title", "Untitled"),
                "text": text,
                "source": feed.feed.get("title", url),
                "url": entry.get("link", ""),
                "published": entry.get("published", datetime.now(timezone.utc).isoformat()),
                "simulated": False,
                "estimated_severity": None,
                "metadata": {},
            })
        logger.info(f"[Feeds] Pulled {len(articles)} articles from {url}")
    except Exception as exc:
        logger.warning(f"[Feeds] Failed to fetch {url}: {exc}")
    return articles


def fetch_newsapi(query: str = "crude oil tanker attack shipping") -> list[dict]:
    """
    Fetch articles from NewsAPI.org (requires NEWS_API_KEY in .env).
    Falls back silently if no key is configured.
    """
    if not NEWS_API_KEY:
        logger.debug("[Feeds] NEWS_API_KEY not set — skipping NewsAPI fetch.")
        return []

    url = "https://newsapi.org/v2/everything"
    params = {
        "q": query,
        "language": "en",
        "sortBy": "publishedAt",
        "pageSize": 20,
        "apiKey": NEWS_API_KEY,
    }
    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        articles = []
        for art in data.get("articles", []):
            articles.append({
                "id": str(uuid.uuid4()),
                "title": art.get("title", ""),
                "text": (art.get("description") or "") + " " + (art.get("content") or ""),
                "source": art.get("source", {}).get("name", "NewsAPI"),
                "url": art.get("url", ""),
                "published": art.get("publishedAt", datetime.now(timezone.utc).isoformat()),
                "simulated": False,
                "estimated_severity": None,
                "metadata": {},
            })
        logger.info(f"[Feeds] NewsAPI returned {len(articles)} articles for query '{query}'")
        return articles
    except Exception as exc:
        logger.warning(f"[Feeds] NewsAPI fetch failed: {exc}")
        return []


def ingest_all_feeds(use_live: bool = True) -> list[dict]:
    """
    Master ingestion function. Tries live feeds; supplements with simulated data.

    Args:
        use_live: Whether to attempt live RSS / NewsAPI polling.

    Returns:
        Combined list of article dicts ready for NER processing.
    """
    articles: list[dict] = []

    if use_live:
        for feed_url in RSS_FEEDS:
            articles.extend(parse_rss_feed(feed_url))
        articles.extend(fetch_newsapi())

    # Always supplement with simulated articles to ensure graph activity
    articles.extend(simulate_feed(n_articles=15, high_risk_ratio=0.5))

    # Deduplicate by URL
    seen_urls: set[str] = set()
    unique: list[dict] = []
    for art in articles:
        if art["url"] not in seen_urls:
            seen_urls.add(art["url"])
            unique.append(art)

    logger.info(f"[Feeds] Total unique articles for this cycle: {len(unique)}")
    return unique


# ─── Streaming Generator (for APScheduler integration) ───────────────────────

def article_stream(
    interval_seconds: int = FEED_POLL_INTERVAL,
    use_live: bool = True,
) -> Generator[list[dict], None, None]:
    """
    Infinite generator that yields fresh article batches on each interval.
    Designed to be consumed by the pipeline's scheduling loop.
    """
    while True:
        yield ingest_all_feeds(use_live=use_live)
        time.sleep(interval_seconds)


if __name__ == "__main__":
    # Quick smoke test
    batch = ingest_all_feeds(use_live=False)
    for art in batch[:3]:
        print(f"\n{'─'*60}")
        print(f"Title: {art['title']}")
        print(f"Text:  {art['text'][:200]}...")
        print(f"Severity: {art['estimated_severity']}")
