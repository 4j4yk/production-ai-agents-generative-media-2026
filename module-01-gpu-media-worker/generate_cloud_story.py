#!/usr/bin/env python3
"""Generate the Little Cloud story images through a running Sana Endpoint."""
from __future__ import annotations

import base64
import json
import os
import statistics
import time
import urllib.error
import urllib.request
from pathlib import Path

MODEL = "Efficient-Large-Model/Sana_1600M_1024px_diffusers"
SEED = 7
SIZE = "512x512"
OUT = Path(__file__).parent / "assets"
CHARACTER = (
    "A small, round, pale-blue storybook cloud with rosy cheeks and a tiny yellow scarf, "
    "soft watercolor and paper-texture illustration, gentle children's picture-book style, "
    "no words or lettering."
)
SCENES = [
    "The cloud drifts over a green meadow at sunrise.",
    "The cloud meets a bright red kite above a field of flowers.",
    "The cloud crosses a blue mountain valley with pine trees.",
    "The cloud floats above a quiet village with red rooftops.",
    "The cloud passes a lighthouse beside a calm ocean.",
    "The cloud gives a gentle shower to a small garden.",
    "The cloud watches fireflies glow above a forest at dusk.",
    "The cloud follows a trail of stars across the evening sky.",
    "The cloud finds a familiar hill beneath a crescent moon.",
    "The cloud arrives above a cozy hilltop cottage at dawn.",
]


def main() -> None:
    base_url = os.environ.get("SANA_ENDPOINT_URL", "").rstrip("/")
    token = os.environ.get("SANA_ENDPOINT_TOKEN", "")
    if not base_url:
        raise SystemExit("Set SANA_ENDPOINT_URL to the running Endpoint URL.")
    if not token:
        raise SystemExit("Set SANA_ENDPOINT_TOKEN to the Endpoint bearer token.")

    OUT.mkdir(parents=True, exist_ok=True)
    latencies: list[float] = []
    batch_started = time.perf_counter()
    for index, scene in enumerate(SCENES, start=1):
        prompt = f"{CHARACTER} Scene: {scene} Keep the same cloud character and scarf."
        body = {
            "model": MODEL,
            "prompt": prompt,
            "size": SIZE,
            "n": 1,
            "response_format": "b64_json",
            "seed": SEED,
            "num_inference_steps": 20,
            "guidance_scale": 4.5,
            "negative_prompt": "",
        }
        request = urllib.request.Request(
            base_url + "/v1/images/generations",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                payload = json.load(response)
        except urllib.error.HTTPError as exc:
            details = exc.read(500).decode(errors="replace")
            raise RuntimeError(f"Endpoint returned HTTP {exc.code}: {details}") from exc
        elapsed = time.perf_counter() - started
        image_data = base64.b64decode(payload["data"][0]["b64_json"], validate=True)
        if not image_data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Endpoint response was not a PNG image")
        (OUT / f"cloud-scene-{index:02d}.png").write_bytes(image_data)
        latencies.append(elapsed)
        print(f"{index}/10 generated in {elapsed:.2f}s")

    batch_seconds = time.perf_counter() - batch_started
    metrics = {
        "idea": "The Little Cloud Who Found Its Way Home",
        "model": MODEL,
        "run_method": "Nebius Serverless AI Endpoint",
        "seed": SEED,
        "size": SIZE,
        "batch_total_seconds": round(batch_seconds, 4),
        "generation_times_seconds": [round(value, 4) for value in latencies],
        "median_generation_seconds": round(statistics.median(latencies), 4),
        "assets": [f"assets/cloud-scene-{index:02d}.png" for index in range(1, 11)],
    }
    (Path(__file__).parent / "latest-run-metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n"
    )
    print(f"Batch total: {batch_seconds:.2f}s; median per image: {statistics.median(latencies):.2f}s")


if __name__ == "__main__":
    main()
