# Module 2 — Little Cloud Media Agent

This is my Homework 2 implementation for the DataTalksClub Production AI Agents for Generative Media course. It adapts the Homework 1 “Little Cloud Who Found Its Way Home” idea and Sana image model into an agent workflow with a serverless GPU tool, an independent image judge, bounded retries, execution tracing, and cleanup.

## Homework answers and run result

1. **GPU tool:** Nebius Serverless AI Endpoint (spot H100).
2. **Media/model:** 512 × 512 storybook illustrations generated with Sana (`Efficient-Large-Model/Sana_1600M_1024px_diffusers`).
3. **Judge criteria:** one small pale-blue cloud with rosy cheeks and a tiny yellow scarf; a green meadow at sunrise; no readable text, letters, signatures/watermarks, logos, or extra cloud characters.

The agent made three image attempts (the first image and two retries). **None passed review.** The judge found a signature, letter-like mark, or watermark in the lower-right corner on each image. It otherwise confirmed the requested character and scene elements. That outcome is retained here rather than presenting a rejected image as accepted.

The run used a configured spot GPU price of **$2.09/GPU-hour**. The logged GPU runtime was **298.45 seconds**, for an estimated **$0.1733 GPU-only cost**. This is an estimate, not a provider invoice, and excludes Token Factory/model charges.

## Little Cloud gallery

### Original Sana Endpoint candidates

The judge marked all three candidates `RETRY` because of signature-like marks.

| Attempt 1 | Attempt 2 | Attempt 3 |
| --- | --- | --- |
| ![Cloud attempt 1](assets/cloud-hw2_20261211-133412_4t3.png) | ![Cloud attempt 2](assets/cloud-hw2_20261211-133436_xab.png) | ![Cloud attempt 3](assets/cloud-hw2_20261211-133447_sro.png) |

### Sana Job options

These four images came from one completed Job. Their generation cost is recorded in [run-summary.json](assets/job-cloud-options/run-summary.json). They are candidate options and have no recorded acceptance verdict.

| Option 1 | Option 2 |
| --- | --- |
| ![Cloud Job option 1](assets/job-cloud-options/image-0.png) | ![Cloud Job option 2](assets/job-cloud-options/image-1.png) |
| ![Cloud Job option 3](assets/job-cloud-options/image-2.png) | ![Cloud Job option 4](assets/job-cloud-options/image-3.png) |

### Wan 2.2 animation preview

[![Animated Little Cloud GIF preview](assets/wan-cloud-preview.gif)](assets/wan_20261214-141748_6n7.mp4)

<video controls width="560" src="https://raw.githubusercontent.com/4j4yk/production-ai-agents-generative-media-2026/main/module-02-media-agent/assets/wan_20261214-141748_6n7.mp4">
  <a href="assets/wan_20261214-141748_6n7.mp4">Open the original Little Cloud video</a>
</video>

[Open the full 5-second MP4](assets/wan_20261214-141748_6n7.mp4).

This optional animation uses the third original Sana candidate. Its source image had a judge-rejected signature, and the clip was not approved by the image judge. The motion runs opposite to the requested direction.

## Files

- `homework-02-agent.ipynb` — the assignment notebook through its homework answers. Notebook outputs are cleared so the committed copy contains no run-specific cloud resource metadata. The run findings and estimated cost are summarized above.
- `agent_utils.py`, `gen.py`, `gpu_utils.py`, `job_gen.py` — course helper modules needed by the notebook. The Job helper is included for the notebook's course workflow; this does not claim a successful Job generation in this run.
- `requirements.txt`, `.env.example` — dependency list and placeholder configuration. Copy `.env.example` to `.env` and fill credentials locally; never commit `.env`.
- `assets/cloud-hw2_*.png` — all three Sana candidates, including the judge-rejected attempts, for review and traceability.
- `assets/wan_20261214-141748_6n7.mp4` — optional image-to-video experiment using Wan 2.2. It is a separate extension, not a video generated or approved by the Homework 2 image agent. The source still had a judge-rejected signature, and the motion runs opposite to the requested direction.

The notebook is based on the course's [Module 2 materials](https://github.com/DataTalksClub/production-ai-agents-for-media-generation/tree/main/02-multi-agent-media-workflows). Run the notebook from this folder after setting up the environment and credentials. A real run starts a billable GPU Endpoint; check the current rate and credits first, then verify that resources are stopped/deleted after use.

## Known quality issue and next iteration

The judge correctly rejected all three Sana candidates because the model repeatedly rendered a signature-like mark despite the negative prompt. For a production pass, add a visual artifact check (crop/inspect the lower-right region or use OCR), strengthen prompt constraints, and consider inpainting/removing the mark before asking the judge to review again. Keep the judge as the final gate; prompt instructions alone did not reliably prevent the artifact.

## Own-image Q1–Q6 experiments

Open `hw2-own-experiments.ipynb` with this folder as the notebook working directory. It supplements the original assignment notebook with experiments on the Little Cloud images. The course quiz uses different fixtures, so use the course instructions for submission answers.

1. Run the setup and Q1 cells. Q1 displays the eight calls from the saved Endpoint run, including start and stop.
2. For Q2–Q3, configure `BUCKET` in your local `.env` and check that the Nebius CLI project owns the bucket. Configure the AWS CLI for its region and verify access. Set the current H100 spot rate and change `RUN_JOB` to `True` only when ready to pay for a GPU Job. Run the Job cell, then the cost cell. If the Job fails, Q3 remains unavailable.
3. For Q4, set `RUN_Q4 = True` and run its cell to judge the three images with the shorter brief.
4. For Q5, inspect the images and adjust the reference labels if needed. Set `RUN_Q5 = True` and run its cell for 15 model judgments. The default references are the original judge's verdicts.
5. Q6 runs a local replay of the first two saved rejected images with a one-batch gate. It reports the replay's review count and whether video is allowed.

The paid switches default to `False`. Local results are written to `outputs/experiments/results.jsonl`, which is ignored by Git. Check Nebius for any still-running Jobs after an interrupted kernel. GPU estimates exclude storage, model API charges and other fees. The recorded reviews in `assets/recorded-reviews.json` come from the original run.

### HW2 storage access
The local, ignored `.env` contains an expiring Nebius S3 key for a dedicated service account. The account's group has `storage.object-editor` access to `jobs/*` in the HW2 bucket. A temporary test object was written, read, listed and deleted successfully. The key expires on December 22, 2026. Reconfigure credentials after expiry. Provisioned resource IDs are recorded locally in ignored `outputs/provisioning-state.json`. Remove the key, group membership, bucket policy rule, service account and group when you no longer need this access. Preserve unrelated bucket policy rules when removing the HW2 rule.


## Recorded own-image experiment results

| Question | Result |
| --- | --- |
| Q1 | 8 tool calls, including start and stop |
| Q2 | 4 images from one completed Job after the six-prompt request was rejected |
| Q3 | $0.032939 per image, estimated GPU-only |
| Q4 | 3 of 3 PASS with the shortened Little Cloud brief |
| Q5 | 15 of 15 matched the original judge's RETRY labels |
| Q6 | 2 reviews in the deterministic one-batch replay |

The Job took 226.95 seconds of client-measured wall time including startup and waiting. At the configured example rate of $2.09/hour, the total estimate is $0.13176. Provider billing may differ. Token Factory charges are excluded. Q5 measures agreement with prior model verdicts, not independent ground truth. Q6 is a replay, and no video was generated. These results apply to the Little Cloud experiment; the course quiz uses different fixtures.

See `assets/job-cloud-options/` for generated images, metrics and the cost calculation, and `assets/judge-experiment-results.json` for judge responses.
