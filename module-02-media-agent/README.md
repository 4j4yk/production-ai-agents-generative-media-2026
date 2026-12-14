# Module 2 — Little Cloud Media Agent

This is my Homework 2 implementation for the DataTalksClub Production AI Agents for Generative Media course. It adapts the Homework 1 “Little Cloud Who Found Its Way Home” idea and Sana image model into an agent workflow with a serverless GPU tool, an independent image judge, bounded retries, execution tracing, and cleanup.

## Homework answers and run result

1. **GPU tool:** Nebius Serverless AI Endpoint (spot H100).
2. **Media/model:** 512 × 512 storybook illustrations generated with Sana (`Efficient-Large-Model/Sana_1600M_1024px_diffusers`).
3. **Judge criteria:** one small pale-blue cloud with rosy cheeks and a tiny yellow scarf; a green meadow at sunrise; no readable text, letters, signatures/watermarks, logos, or extra cloud characters.

The agent made three image attempts (the first image and two retries). **None passed review.** The judge found a signature, letter-like mark, or watermark in the lower-right corner on each image. It otherwise confirmed the requested character and scene elements. That outcome is retained here rather than presenting a rejected image as accepted.

The run used a configured spot GPU price of **$2.09/GPU-hour**. The logged GPU runtime was **298.45 seconds**, for an estimated **$0.1733 GPU-only cost**. This is an estimate, not a provider invoice, and excludes Token Factory/model charges.

## Files

- `homework-02-agent.ipynb` — the assignment notebook through its homework answers. Notebook outputs are cleared so the committed copy contains no run-specific cloud resource metadata. The run findings and estimated cost are summarized above.
- `agent_utils.py`, `gen.py`, `gpu_utils.py`, `job_gen.py` — course helper modules needed by the notebook. The Job helper is included for the notebook's course workflow; this does not claim a successful Job generation in this run.
- `requirements.txt`, `.env.example` — dependency list and placeholder configuration. Copy `.env.example` to `.env` and fill credentials locally; never commit `.env`.
- `assets/cloud-hw2_*.png` — all three Sana candidates, including the judge-rejected attempts, for review and traceability.
- `assets/wan_20261214-141748_6n7.mp4` — optional image-to-video experiment using Wan 2.2. It is a separate extension, not a video generated or approved by the Homework 2 image agent. The source still had a judge-rejected signature, and the motion runs opposite to the requested direction.

The notebook is based on the course's [Module 2 materials](https://github.com/DataTalksClub/production-ai-agents-for-media-generation/tree/main/02-multi-agent-media-workflows). Run the notebook from this folder after setting up the environment and credentials. A real run starts a billable GPU Endpoint; check the current rate and credits first, then verify that resources are stopped/deleted after use.

## Known quality issue and next iteration

The judge correctly rejected all three Sana candidates because the model repeatedly rendered a signature-like mark despite the negative prompt. For a production pass, add a visual artifact check (crop/inspect the lower-right region or use OCR), strengthen prompt constraints, and consider inpainting/removing the mark before asking the judge to review again. Keep the judge as the final gate; prompt instructions alone did not reliably prevent the artifact.
