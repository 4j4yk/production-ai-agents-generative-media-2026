# Module 1 — GPU Media Worker

## Creative idea

**The Little Cloud Who Found Its Way Home:** ten children's storybook illustrations follow the same small, round, pale-blue cloud, with rosy cheeks and a tiny yellow scarf, through different scenes.

## Model and run

- Model: Sana (`Efficient-Large-Model/Sana_1600M_1024px_diffusers`)
- Modality: image, 512 × 512 PNG
- Runtime: Nebius Serverless AI Endpoint
- GPU: preemptible NVIDIA L40S Intel, `eu-north1`
- Seed: 7

The [generation script](generate_cloud_story.py) uses the Endpoint's OpenAI-compatible `/v1/images/generations` route. It reads credentials from `SANA_ENDPOINT_URL` and `SANA_ENDPOINT_TOKEN`; do not commit credentials. It creates ten images in one run and writes `latest-run-metrics.json`.

To run it, start the Endpoint, set those two environment variables in your shell, then run:

```bash
python3 generate_cloud_story.py
```

## Measured run

- Startup: 144.407 seconds, from provisioning start to model-loading start
- Model load: 48.842 seconds, from model-loading start to server ready
- Ten image requests: 26.0324 seconds total
- Median request time: 2.5737 seconds per image
- Displayed preemptible GPU rate: $0.65 per GPU-hour
- Projected cost at N = 1,000: about **$0.00050 per image**, GPU-only

The projection follows lesson 05: fixed run cost / N + median generation cost per asset. It excludes CPU, RAM, and disk. The Usage page had not posted actual charges when checked; the run report distinguishes this benchmark projection from total Endpoint uptime, which included idle time and earlier notebook calls.

## Files

- `assets/cloud-scene-01.png` … `assets/cloud-scene-10.png` — generated images
- `homework-metrics.json` — complete timings, rates, and cost estimates
- `homework-answers.md` — concise answers to Homework 1 questions

For a new run, existing asset filenames are overwritten. Copy the assets or change the output folder before rerunning if you want to preserve this original batch.
