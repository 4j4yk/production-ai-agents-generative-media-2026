"""Offline tests of the homework driver. No cloud credentials or GPU needed."""
import asyncio
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))
import run_homework as hw


class FakeBatch:
    def __init__(self, folder):
        self.folder = folder
        self.bucket = "test-bucket"
        self.prefix = "runs/test"
        self.s3 = SimpleNamespace(put_object=lambda **kwargs: None)
        self.orders = {}
        self.cancelled = set()

    def show_account(self):
        pass

    def submit(self, label, orders):
        self.orders[label] = orders
        return label


class HomeworkTests(unittest.TestCase):
    def exercise(self, budget):
        with tempfile.TemporaryDirectory() as folder:
            batch = FakeBatch(Path(folder))
            now = datetime.now(timezone.utc)

            def info(job_id):
                state = ("CANCELLED" if job_id in batch.cancelled else "RUNNING") if job_id == "first" else "COMPLETED"
                return {"metadata": {"created_at": now.isoformat()},
                        "status": {"state": state, "finished_at": now.isoformat()}}

            def cancel(job_id, label):
                batch.cancelled.add(job_id)
                return "CANCELLED"

            def fingerprints(_, label):
                orders = batch.orders.get(label, [])
                if label == "first":
                    orders = orders[:3]
                return {r["id"]: {"sha256": r["id"]} for r in orders}

            async def review(_, label, job_id, order, judge):
                return {"id": order["id"], "verdict": "PASS", "tokens_in": 100, "tokens_out": 10}

            args = SimpleNamespace(run_id="test-run", spot_rate=2.0, budget_usd=budget,
                                   timeout_min=20, deadline_min=180, min_pass=0.7,
                                   judge_input_rate=0.1, judge_output_rate=0.3)
            with contextlib.ExitStack() as stack:
                stack.enter_context(patch.dict(os.environ, {"BUCKET": "test-bucket"}))
                stack.enter_context(patch.object(hw, "SpotBatch", return_value=batch))
                stack.enter_context(patch.object(hw, "check_judge_account", new=AsyncMock()))
                stack.enter_context(patch.object(hw, "live_judge", return_value=object()))
                stack.enter_context(patch.object(hw, "review_picture", side_effect=review))
                stack.enter_context(patch.object(hw, "job_info", side_effect=info))
                stack.enter_context(patch.object(hw, "finished_time", return_value=now))
                stack.enter_context(patch.object(hw, "cancel_and_wait", side_effect=cancel))
                stack.enter_context(patch.object(hw, "fingerprints", side_effect=fingerprints))
                stack.enter_context(patch.object(hw, "first_snapshot", side_effect=lambda b: fingerprints(b, "first")))
                stack.enter_context(patch.object(hw, "drawn_order_ids", side_effect=lambda b, label: set(fingerprints(b, label))))
                stack.enter_context(patch.object(hw, "picture_keys", return_value=iter(range(3))))
                def pause_submit(b, label, orders, pause):
                    return b.submit(label, orders)
                stack.enter_context(patch.object(hw, "submit_pausing_worker", side_effect=pause_submit))
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                asyncio.run(hw.run(args))
            return json.loads((Path(folder) / "summary.json").read_text()), batch

    def test_complete_and_resume(self):
        report, batch = self.exercise(100)
        self.assertEqual(report["outcome"], "completed")
        self.assertEqual(report["completed_records"], 200)
        self.assertEqual(report["accepted_illustrations"], 200)
        self.assertEqual(report["regenerated_count"], 0)
        self.assertEqual(report["peak_parallel_jobs"], 1)
        self.assertEqual(len(batch.orders["resume"]), 22)
        self.assertEqual(batch.cancelled, {"first"})

    def test_budget_prevents_submission(self):
        report, batch = self.exercise(0.001)
        self.assertEqual(report["outcome"], "budget")
        self.assertEqual(batch.orders, {})


if __name__ == "__main__":
    unittest.main()
