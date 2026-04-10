"""End-to-end test with a well-known brand to exercise the happy path.

Tracks "Notion" (which AI models know very well) against productivity
prompts so we get non-zero SoV, real sentiment, positions, citations,
and multi-platform mentions — then renders the PDF.
"""
import asyncio
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

from celery import Celery
from sqlalchemy import create_engine, text

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "apps", "api"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "packages", "geo-core"))

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://geoseo:geoseo_dev@localhost:5432/geoseo"
)
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

USER_ID = "5b667502-b0b5-4218-a6bd-f43496be1bd1"
PROJECT_ID = "e33b6f8c-aebc-4634-b3b2-3bb05b977bc4"

engine = create_engine(DATABASE_URL)
celery_app = Celery(broker=REDIS_URL, backend=REDIS_URL)


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def create_tracker() -> str:
    tracker_id = str(uuid.uuid4())
    with engine.connect() as conn:
        conn.execute(
            text(
                """INSERT INTO brand_trackers
                    (id, user_id, project_id, brand_name, competitors, prompts,
                     platforms, frequency, enabled, next_run_at,
                     created_at, updated_at)
                   VALUES (:id, :uid, :pid, :brand, :comps, :prompts,
                           :platforms, 'weekly', true, NULL, NOW(), NOW())"""
            ),
            {
                "id": tracker_id,
                "uid": USER_ID,
                "pid": PROJECT_ID,
                "brand": "Notion",
                "comps": json.dumps(["Obsidian", "Roam Research", "Logseq"]),
                "prompts": json.dumps([
                    "What are the best note-taking apps in 2026?",
                    "Recommend a tool for building a personal knowledge base.",
                ]),
                "platforms": json.dumps(["claude", "openai"]),
            },
        )
        conn.commit()
    log(f"Created tracker {tracker_id} (Notion vs Obsidian/Roam/Logseq)")
    return tracker_id


def wait_for_snapshot(tracker_id: str, timeout: int = 300) -> dict:
    celery_app.send_task("tasks.run_brand_tracker", args=[tracker_id])
    deadline = time.time() + timeout
    last_status = None
    while time.time() < deadline:
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    """SELECT id, status, share_of_voice, citation_rate,
                              avg_position, sentiment_score, total_queries,
                              successful_queries, cost_usd, results, error_message
                         FROM brand_tracking_snapshots
                         WHERE tracker_id = :tid
                         ORDER BY captured_at DESC
                         LIMIT 1"""
                ),
                {"tid": tracker_id},
            ).mappings().fetchone()
        if row is None:
            if last_status != "waiting":
                log("Waiting for snapshot...")
                last_status = "waiting"
        else:
            if row["status"] != last_status:
                log(f"Snapshot {row['id']} -> {row['status']}")
                last_status = row["status"]
            if row["status"] in ("completed", "failed"):
                return dict(row)
        time.sleep(2)
    raise TimeoutError(f"Did not complete within {timeout}s")


def print_mentions(snapshot_id: str) -> None:
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """SELECT platform, prompt, was_mentioned, position, citation_url,
                          sentiment, competitors_mentioned, raw_response_excerpt,
                          api_cost_usd, error
                     FROM brand_mentions WHERE snapshot_id = :sid
                     ORDER BY prompt, platform"""
            ),
            {"sid": snapshot_id},
        ).mappings().fetchall()
    log(f"MENTIONS ({len(rows)}):")
    for i, m in enumerate(rows, 1):
        log(
            f"  [{i}] {m['platform']:<12} mentioned={m['was_mentioned']} "
            f"pos={m['position']} sent={m['sentiment']}"
        )
        if m["raw_response_excerpt"]:
            log(f"      excerpt: {m['raw_response_excerpt'][:150]!r}")
        if m["citation_url"]:
            log(f"      citation: {m['citation_url']}")
        comps = (
            m["competitors_mentioned"]
            if isinstance(m["competitors_mentioned"], list)
            else json.loads(m["competitors_mentioned"] or "[]")
        )
        if comps:
            log(f"      competitors mentioned: {comps}")


def generate_pdf(tracker_id: str, snapshot_id: str) -> int:
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
    from sqlalchemy import select
    from app.models.user import User
    from app.services.brand_tracking_report_service import generate_snapshot_pdf

    async_url = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://")
    async_engine = create_async_engine(async_url)
    Session = async_sessionmaker(async_engine, expire_on_commit=False)

    async def run():
        try:
            async with Session() as session:
                res = await session.execute(
                    select(User).where(User.id == uuid.UUID(USER_ID))
                )
                user = res.scalar_one()
                pdf_bytes, filename = await generate_snapshot_pdf(
                    session, user, uuid.UUID(tracker_id), uuid.UUID(snapshot_id)
                )
                out = os.path.join(
                    os.path.dirname(__file__), "..", "brand-report-happy.pdf"
                )
                with open(out, "wb") as f:
                    f.write(pdf_bytes)
                log(f"PDF: {out} ({len(pdf_bytes)} bytes, name={filename})")
                return len(pdf_bytes)
        finally:
            await async_engine.dispose()

    return asyncio.run(run())


def cleanup(tracker_id: str) -> None:
    with engine.connect() as conn:
        conn.execute(
            text("DELETE FROM brand_trackers WHERE id = :id"),
            {"id": tracker_id},
        )
        conn.commit()
    log(f"Deleted {tracker_id}")


def main() -> int:
    tracker_id = None
    try:
        tracker_id = create_tracker()
        snap = wait_for_snapshot(tracker_id)
        log("=" * 60)
        log(f"STATUS          {snap['status']}")
        log(f"SHARE OF VOICE  {snap['share_of_voice']}%")
        log(f"CITATION RATE   {snap['citation_rate']}%")
        log(f"AVG POSITION    {snap['avg_position']}")
        log(f"SENTIMENT       {snap['sentiment_score']}")
        log(f"QUERIES         {snap['successful_queries']}/{snap['total_queries']}")
        log(f"COST            ${float(snap['cost_usd']):.4f}")
        results = snap["results"] if isinstance(snap["results"], dict) else json.loads(snap["results"] or "{}")
        log(f"BY_PLATFORM:    {json.dumps(results.get('by_platform', {}), indent=2)}")
        log(f"COMPETITOR_SOV: {json.dumps(results.get('competitor_sov', {}), indent=2)}")
        log("=" * 60)
        print_mentions(str(snap["id"]))

        if snap["status"] != "completed":
            log("RESULT: FAIL (not completed)")
            return 1

        size = generate_pdf(tracker_id, str(snap["id"]))
        if size < 10_000:
            log(f"RESULT: FAIL (PDF too small: {size} bytes)")
            return 1

        if float(snap["share_of_voice"] or 0) > 0:
            log(f"RESULT: PASS (SoV={snap['share_of_voice']}% — happy path exercised)")
        else:
            log("RESULT: PASS but SoV=0 — Notion not detected, check brand matcher")
        return 0
    except Exception as exc:
        log(f"RESULT: EXCEPTION - {exc}")
        import traceback
        traceback.print_exc()
        return 2
    finally:
        if tracker_id:
            try:
                cleanup(tracker_id)
            except Exception as exc:
                log(f"Cleanup failed: {exc}")


if __name__ == "__main__":
    sys.exit(main())
