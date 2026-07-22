"""
main.py
───────
Continuous data ingestion pipeline for O.A.S.I.S.
Wires together Feeds -> NER Inference -> Graph Writer.
Runs on a scheduled interval.
"""

import time
import argparse
from loguru import logger
from apscheduler.schedulers.background import BackgroundScheduler

from data_pipeline.feeds import ingest_all_feeds
from data_pipeline.ner_infer import get_ner
from data_pipeline.graph_writer import get_graph_writer

def pipeline_job(use_live: bool = True):
    logger.info("=== Starting Data Pipeline Cycle ===")
    
    # 1. Ingest feeds
    articles = ingest_all_feeds(use_live=use_live)
    if not articles:
        logger.info("No new articles found. Cycle complete.")
        return
        
    # 2. Run NER Inference
    ner = get_ner()
    enriched_articles = ner.process_batch(articles)
    
    # 3. Write to Graph
    gw = get_graph_writer()
    gw.write_batch(enriched_articles)
    
    logger.info("=== Data Pipeline Cycle Complete ===")

def main():
    parser = argparse.ArgumentParser(description="O.A.S.I.S Data Pipeline")
    parser.add_argument("--demo", action="store_true", help="Run once with simulated data and exit.")
    parser.add_argument("--interval", type=int, default=300, help="Polling interval in seconds (default 300).")
    args = parser.parse_args()
    
    if args.demo:
        logger.info("Running in DEMO mode (one cycle, synthetic data).")
        pipeline_job(use_live=False)
        return
        
    logger.info(f"Starting continuous pipeline. Polling every {args.interval} seconds.")
    scheduler = BackgroundScheduler()
    scheduler.add_job(pipeline_job, 'interval', seconds=args.interval, kwargs={"use_live": True})
    scheduler.start()
    
    # Run first cycle immediately
    pipeline_job(use_live=True)
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Shutting down pipeline...")
        scheduler.shutdown()
        get_graph_writer().close()

if __name__ == "__main__":
    main()
