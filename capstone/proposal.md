# Capstone Proposal: Personalized Cloud Storybook Studio

**Production AI Agents for Generative Media | 2026 Cohort**
**Status:** Initial proposal; cost and SLO targets will be checked against the first measured batch.

## 1. Problem and user

Teachers, parents, and independent storytellers need a simple way to turn a short story brief into a small, consistent media package. The Studio will create an illustrated scene and spoken narration for each brief, then animate a reproducible sample as a short keepsake clip. It extends the cloud character explored in Module 1 and demonstrates a useful, repeatable media workflow rather than a one-off generation.

## 2. Input records and batch

- **Dataset:** 100 synthetic story briefs; no real names or personal data.
- **Format/schema:** CSV with `id`, `character_name`, `character_description`, `story_theme`, `scene`, `narration_text`, `visual_style`, and `voice`.
- **Batch:** one image and one narration per record (100 each); animate 10 records selected deterministically with `seed=42`.

## 3. GPU media models

| Role | Model ID and pinned revision | Modality / target | License |
|---|---|---|---|
| Image | `Efficient-Large-Model/Sana_1600M_1024px_diffusers` @ `ac0da2ff55fbe434795be0dce883042e4d49e2fc` | Text-to-image; L40S `gpu-l40s-a`, `1gpu-8vcpu-32gb`; 1024x1024, 20 steps | [Apache-2.0; review Gemma text-encoder terms and model-card research-use note](https://huggingface.co/Efficient-Large-Model/Sana_1600M_1024px_diffusers/blob/main/LICENSE) |
| Speech | `hexgrad/Kokoro-82M` @ `f3ff3571791e39611d31c381e3a41a3af07b4987` | Text-to-speech; L40S `gpu-l40s-a`, `1gpu-8vcpu-32gb`; `af_heart` voice | [Apache-2.0](https://huggingface.co/hexgrad/Kokoro-82M) |
| Video | `Wan-AI/Wan2.2-TI2V-5B-Diffusers` @ `b8fff7315c768468a5333511427288870b2e9635` | Image/text-to-video; L40S `gpu-l40s-a`, `1gpu-8vcpu-32gb`; 832x480, 5 seconds | [Model card and license](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B-Diffusers) |

All three GPU models will run as Nebius Serverless AI workloads. A structured-output planner will prepare prompts from each brief (Ollama for local development; configurable OpenAI-compatible API for deployment). Model IDs, revisions, prompts, seeds, and generation settings will be recorded for reproducibility.

## 4. Pipeline and quality checks

The planner validates each brief and produces image, narration, and motion instructions. Image and speech jobs run in batches; video generation runs asynchronously for the 10 sampled records. Each record gets a persisted job ID, status, attempt count, and output manifest in S3-compatible object storage. Stable record keys make retries idempotent; after interruption, the worker resumes unfinished records and skips accepted outputs.

Before accepting a package, automated checks and a judge enforce:

1. **Illustration:** the requested character and scene are present, with no readable text or watermark.
2. **Narration:** the output file is valid, non-empty, and within the expected duration range for the supplied script.

A 20-record human-labeled golden set will compare judge verdicts with human review and establish a quality baseline. Traces will capture per-record latency, attempts, model revision, verdict, and cost. The initial SLO is at least 95% accepted within two retries; p95 generation targets are 30 seconds per image, 15 seconds per narration, and 300 seconds per five-second video after workers are ready. These targets will be revised if the measured baseline does not support them.

## 5. Initial budget estimate

Budget uses the **$0.65/GPU-hour L40S rate observed in the Nebius console on Dec. 7, 2026**. Rates vary by region and time; verify the console quote before the run. See [Nebius GPU pricing](https://nebius.com/prices). Generation baselines are from the course landscape: Sana 4.42 s/image, Kokoro 1.88 s/narration, and Wan TI2V-5B 157.49 s/video. Fixed startup and model-load estimates are scaled from the course example's L40S measurements. Assume two image jobs, one speech job, two video jobs, and 20% retries (120 image generations, 120 narrations, 12 videos).

| Workload | Marginal generation cost | Fixed startup + load | Estimated GPU cost |
|---|---:|---:|---:|
| 120 images | $0.096 | $0.096 | $0.192 |
| 120 narrations | $0.041 | $0.044 | $0.085 |
| 12 videos | $0.341 | $0.261 | $0.602 |
| **GPU estimate** | **$0.478** | **$0.400** | **$0.878** |

Estimated vCPU and RAM charges add about **$0.13** using the observed `8 vCPU + 32 GiB` hourly rates and estimated worker time, for an initial compute budget of **about $1.01**. This estimate excludes object storage, planner/judge API usage, taxes, and overruns beyond the retry allowance. Set a **$5 run budget cap** and record actual billed cost per accepted asset.

**Deliverable:** public MIT-licensed repository with a runnable agent, sample synthetic dataset, evaluation set, traces/metrics, and documented reproducible batch run on Nebius Serverless AI.
