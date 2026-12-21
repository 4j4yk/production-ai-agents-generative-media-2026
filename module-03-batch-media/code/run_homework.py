"""HW3 illustration run. No cloud work occurs unless the 'run' command is used."""
import argparse
import asyncio
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import batch_jobs
from batch_costs import check_judge_account, live_judge, review_picture
from batch_jobs import SpotBatch, read_rows, wait_for_jobs
from module2 import LLMPrice
from spot_resume import (
    cancel_and_wait, drawn_order_ids, fingerprints, first_snapshot,
    job_info, picture_keys, submit_pausing_worker, finished_time,
)
import hw3_env  # noqa: F401

ORDERS = Path(__file__).resolve().parents[1] / "assets/kids.csv"
REVIEW_RESERVE = 0.001  # admission estimate per picture, not a provider price


def utc_now():
    return datetime.now(timezone.utc)


def save(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2) + "\n")
    tmp.replace(path)


def plan():
    orders = read_rows(ORDERS)
    assert len(orders) == 200 and len({r["id"] for r in orders}) == 200
    assert all(all(r.get(k, "").strip() for k in
                   ("id", "name", "age", "wishlist", "wish", "greeting", "prompt"))
               for r in orders)
    return [orders[i:i + 25] for i in range(0, len(orders), 25)]


async def run(args):
    groups = plan()
    bucket = os.getenv("BUCKET")
    if not bucket:
        raise ValueError("Set BUCKET in the environment or Module 2 .env.")
    await check_judge_account()
    batch_jobs.JOB_TIMEOUT = f"{args.timeout_min}m"
    batch = SpotBatch(bucket, run_id=args.run_id)
    batch.show_account()
    config = {
        "orders_sha256": hashlib.sha256(ORDERS.read_bytes()).hexdigest(),
        "spot_rate": args.spot_rate, "budget_usd": args.budget_usd,
        "timeout_min": args.timeout_min, "deadline_min": args.deadline_min,
        "min_pass": args.min_pass, "judge_input_rate": args.judge_input_rate,
        "judge_output_rate": args.judge_output_rate,
    }
    state_path = batch.folder / "homework-state.json"
    if state_path.exists():
        state = json.loads(state_path.read_text())
        if state["config"] != config:
            raise ValueError("Run settings changed. Reuse the original settings or choose a new run ID.")
        if state.get("final"):
            print("Existing final report:", batch.folder / "summary.json")
            return
    else:
        state = {"config": config, "started": utc_now().isoformat(),
                 "jobs": {}, "reviews": {}, "outcome": "in_progress"}
        save(state_path, state)
    started = datetime.fromisoformat(state["started"])
    end_by = started.timestamp() + args.deadline_min * 60
    price = LLMPrice(input_per_m=args.judge_input_rate, output_per_m=args.judge_output_rate)

    def spent():
        gpu = sum(j.get("seconds", 0) for j in state["jobs"].values()) * args.spot_rate / 3600
        reviews = list(state["reviews"].values())
        return gpu + price.cost(sum(r.get("tokens_in", 0) for r in reviews),
                                sum(r.get("tokens_out", 0) for r in reviews))

    def admit(count):
        if time.time() >= end_by:
            raise RuntimeError("deadline")
        reserve = args.timeout_min / 60 * args.spot_rate + count * REVIEW_RESERVE
        if spent() + reserve > args.budget_usd:
            raise RuntimeError("budget")

    def track(label, job_id):
        state["jobs"].setdefault(label, {"id": job_id})
        save(state_path, state)

    def finish(label):
        job = state["jobs"][label]
        info = job_info(job["id"])
        status = info["status"]
        created = datetime.fromisoformat(info["metadata"]["created_at"])
        try:
            end = finished_time(batch, label, info)
        except (ValueError, RuntimeError):
            end = utc_now()  # Upper estimate when the provider has no finish timestamp.
        job.update(state=status["state"], seconds=max(0, (end - created).total_seconds()))
        save(state_path, state)
        return status["state"]

    def submit(label, orders, pause=None):
        receipt = batch.folder / f"{label}-job.json"
        if not receipt.exists():
            admit(len(orders))
        job_id = (submit_pausing_worker(batch, label, orders, pause)
                  if pause else batch.submit(label, orders))
        track(label, job_id)
        print(f"Job {label}: {job_id}", flush=True)
        return job_id

    def monitor(label, pause=None):
        job = state["jobs"][label]
        if "seconds" in job:
            return job["state"]
        previous_status = None
        while True:
            info = job_info(job["id"])
            status = info["status"]["state"]
            if status != previous_status:
                print(f"{label}: {status}", flush=True)
                previous_status = status
            if status in batch_jobs.TERMINAL:
                return finish(label)
            elapsed = (utc_now() - datetime.fromisoformat(info["metadata"]["created_at"])).total_seconds()
            if time.time() >= end_by or spent() + elapsed * args.spot_rate / 3600 >= args.budget_usd:
                cancel_and_wait(job["id"], label)
                finish(label)
                raise RuntimeError("deadline or budget")
            if pause and sum(1 for _ in picture_keys(batch, label)) >= pause:
                cancel_and_wait(job["id"], label)
                return finish(label)
            time.sleep(5)

    outcome = "completed"
    before = {}
    drawn = set()
    originals_unchanged = None
    try:
        submit("first", groups[0], pause=3)
        monitor("first", pause=3)
        before = first_snapshot(batch)
        remaining = [r for r in groups[0] if r["id"] not in before]
        if not remaining or len(before) == 0:
            raise RuntimeError("Interruption did not produce a partial group.")
        submit("resume", remaining)
        if monitor("resume") != "COMPLETED":
            raise RuntimeError("Replacement Job did not complete.")
        drawn = drawn_order_ids(batch, "resume")
        now = fingerprints(batch, "first")
        originals_unchanged = all(
            k in now and now[k]["sha256"] == value["sha256"] for k, value in before.items()
        )
        if not originals_unchanged:
            raise RuntimeError("Original PNG fingerprints changed.")

        judge = live_judge()

        async def review_group(label, orders):
            job_id = state["jobs"][label]["id"]
            for order in orders:
                key = f"{label}/{order['id']}"
                if key in state["reviews"]:
                    continue
                if time.time() >= end_by or spent() + REVIEW_RESERVE > args.budget_usd:
                    raise RuntimeError("deadline or budget during review")
                timeout = max(1, end_by - time.time())
                review = await asyncio.wait_for(
                    review_picture(batch, label, job_id, order, judge), timeout=timeout
                )
                state["reviews"][key] = review
                save(state_path, state)
            print(f"{label}: {len(state['reviews'])}/200 reviews saved", flush=True)

        async def review_all():
            await review_group("first", [r for r in groups[0] if r["id"] in before])
            await review_group("resume", remaining)
            for index, orders in enumerate(groups[1:], 2):
                reviews = list(state["reviews"].values())
                if reviews and sum(r["verdict"] == "PASS" for r in reviews) / len(reviews) < args.min_pass:
                    raise RuntimeError("minimum acceptance rate")
                label = f"group-{index:02d}"
                submit(label, orders)
                if monitor(label) != "COMPLETED":
                    raise RuntimeError(f"{label} did not complete.")
                await review_group(label, orders)

        await review_all()
        if len(state["reviews"]) != 200 or any(
            r["verdict"] not in {"PASS", "RETRY"} for r in state["reviews"].values()
        ):
            raise RuntimeError("incomplete or unparseable reviews")
    except (Exception, KeyboardInterrupt) as exc:
        outcome = str(exc) or type(exc).__name__
        print("Run stopped:", outcome)
    finally:
        # Reconcile Jobs already submitted if an exception interrupted a poll.
        for label, job in state["jobs"].items():
            if "seconds" not in job:
                try:
                    info = job_info(job["id"])
                    if info["status"]["state"] not in batch_jobs.TERMINAL:
                        cancel_and_wait(job["id"], label)
                    finish(label)
                except Exception as exc:
                    print("Check Job manually:", job["id"], type(exc).__name__)
        ended = utc_now()
        reviews = list(state["reviews"].values())
        complete_ids = set()
        for label in state["jobs"]:
            try:
                complete_ids.update(fingerprints(batch, label))
            except Exception as exc:
                print("Could not verify PNGs for", label, type(exc).__name__)
        accepted = sum(r["verdict"] == "PASS" for r in reviews)
        first_created = started
        if state["jobs"]:
            try:
                first_created = datetime.fromisoformat(
                    job_info(next(iter(state["jobs"].values()))["id"])["metadata"]["created_at"]
                )
            except Exception:
                pass
        report = {
            "records": 200, "completed_records": len(complete_ids), "outcome": outcome,
            "job_ids": [j["id"] for j in state["jobs"].values()],
            "peak_parallel_jobs": 1 if state["jobs"] else 0,
            "actual_wall_min": (ended - first_created).total_seconds() / 60,
            "total_cost_usd": round(spent(), 6), "accepted_illustrations": accepted,
            "reviewed_illustrations": sum(r["verdict"] in ("PASS", "RETRY", "UNPARSEABLE") for r in reviews),
            "completed_before_interruption": sorted(before),
            "generated_on_resume": sorted(drawn),
            "regenerated_count": len(set(before) & drawn),
            "original_fingerprints_unchanged": originals_unchanged,
            "cost_basis": "Estimated GPU create-to-finish time plus judge token usage; excludes storage and other fees.",
            "configuration": config,
        }
        save(batch.folder / "summary.json", report)
        try:
            batch.s3.put_object(Bucket=batch.bucket, Key=f"{batch.prefix}/summary.json",
                                Body=json.dumps(report, indent=2).encode(),
                                ContentType="application/json")
        except Exception as exc:
            print("Could not upload summary; local copy saved:", type(exc).__name__)
        state["outcome"] = outcome
        state["final"] = outcome == "completed"
        save(state_path, state)
        print(json.dumps(report, indent=2))
        print("Saved:", batch.folder / "summary.json")


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("plan")
    p = sub.add_parser("run", help="Submit billable Jobs")
    p.add_argument("--run-id", required=True)
    p.add_argument("--spot-rate", type=float, required=True, help="USD per H100 GPU-hour")
    p.add_argument("--judge-input-rate", type=float, required=True, help="USD per million input tokens")
    p.add_argument("--judge-output-rate", type=float, required=True, help="USD per million output tokens")
    p.add_argument("--budget-usd", type=float, required=True)
    p.add_argument("--timeout-min", type=int, required=True)
    p.add_argument("--deadline-min", type=int, required=True)
    p.add_argument("--min-pass", type=float, required=True)
    p.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if args.command == "plan":
        groups = plan()
        print(f"{sum(map(len, groups))} orders, {len(groups)} groups, one Spot GPU at a time.")
        print("First group: interrupt after 3 pictures; resume only missing IDs.")
        return
    if not args.execute:
        parser.error("Add --execute to authorize billable GPU Jobs.")
    import math
    if not all(math.isfinite(v) for v in (args.spot_rate, args.budget_usd, args.min_pass,
                                          args.judge_input_rate, args.judge_output_rate)):
        parser.error("Rates and limits must be finite.")
    if not (args.spot_rate > 0 and args.budget_usd > 0 and args.timeout_min > 0
            and args.deadline_min > 0 and 0 <= args.min_pass <= 1
            and args.judge_input_rate >= 0 and args.judge_output_rate >= 0):
        parser.error("Rates and limits must be valid positive values; pass rate must be between 0 and 1.")
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
