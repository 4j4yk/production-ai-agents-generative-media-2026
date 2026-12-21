# Module 3 — Little Cloud batch illustrations

> Current evidence and quiz answers are in [results](results). See the continuation notes below for the final run status.

The [Factory Scale Challenge](https://datatalks.club/courses/production-ai-agents-generative-media/03-batch-media-generation-at-scale/homework) asks for 200 personalized illustrations, an interrupted Job, recovery without redrawing saved orders, and measured cost and quality. The course worker generates text and illustrations. Voice and video are outside the required run.

## Status

- The local order CSV preserves the 200 course order IDs. The Little Cloud prompts, wishes and greetings are prepared.
- The course notebooks are included in [code](code). Detailed replay recordings are kept locally. Replay figures describe the course example, so they cannot be used as our homework measurements.
- The local order checks, offline lesson replays and simulated driver tests passed. Token Factory model access was verified. Nebius CLI sign-in and S3 access for the HW3 path still need setup.
- Live Jobs and quality pilots were run. See the recorded results and continuation notes below.

## Little Cloud gallery

Three illustrations from the HW3 run that received a PASS from the image judge. These examples omit the private order records.

| Helicopter | Roller skates | Bicycle |
| --- | --- | --- |
| ![Cloud with helicopter](assets/gallery/little-cloud-01.png) | ![Cloud with roller skates](assets/gallery/little-cloud-02.png) | ![Cloud with bicycle](assets/gallery/little-cloud-03.png) |

## Order data

The personalized order CSV files and detailed receipts are kept locally. Download the [course 200-order CSV](https://github.com/DataTalksClub/production-ai-agents-for-media-generation/blob/main/examples/mediafactory/data/kids.csv) as `assets/kids-source.csv`, then run `python prepare_orders.py` to create `assets/kids.csv`. These files are ignored by Git. For offline lesson replays, also obtain the course recordings from the Module 3 course code and place them under `assets/batch-costs/` and `assets/run-limits/`.

## Run from your own Nebius account

1. Sign in to the CLI from Mac Terminal if needed.

   ```zsh
   nebius storage bucket list --parent-id project-e00ffmjdpr00k3k22a7hn1
   nebius config get parent-id
   ```

2. Set up a bucket in that project and grant the notebook credentials access to its HW3 run prefix, including bucket checks, listing, reading and writing. The Job must also be able to mount the bucket read/write. Use narrowly scoped credentials. Existing HW2 credentials may only access its own prefix.
3. Copy `.env.example` to `.env` in this folder and fill in the bucket and storage credentials locally. The Token Factory key can be inherited from Module 2. Shell variables take precedence. Keep secrets out of Git.
4. Open JupyterLab using the Python environment used for HW2. From Mac Terminal

   ```zsh
   cd /Users/hq/git_projects/production-ai-agents-generative-media-2026/module-03-batch-media/code
   source /Users/hq/git_projects/production-ai-agents-course/homework-02-media-agent/.venv/bin/activate
   jupyter lab
   ```

5. Open [00-hw3-preflight.ipynb](code/00-hw3-preflight.ipynb) and run the cells in order. These checks do not submit Jobs. Review the account and bucket before continuing. The preflight cannot verify write or Job-mount permissions without a write or Job.
6. Review the current H100 Spot and Token Factory rates for your region. Choose a budget, deadline, Job timeout and minimum judge pass rate. Run `python run_homework.py plan` with the same environment to inspect the plan.
7. When ready, run the command below with the rates and limits you have chosen. It submits billable Spot Jobs and makes paid judge calls. Replace the values in angle brackets first.

   ```zsh
   python run_homework.py run --run-id little-cloud-hw3 \
     --spot-rate <USD_PER_GPU_HOUR> \
     --judge-input-rate <USD_PER_MILLION_INPUT_TOKENS> \
     --judge-output-rate <USD_PER_MILLION_OUTPUT_TOKENS> \
     --budget-usd <BUDGET> --timeout-min <JOB_TIMEOUT> \
     --deadline-min <RUN_DEADLINE> --min-pass <PASS_FRACTION> --execute
   ```

The driver uses eight groups of 25, one Job at a time. It pauses and cancels the first group after three pictures, resumes only missing IDs, checks fingerprints and reviews each picture. The budget is an estimate based on supplied rates and measured usage. It is not a provider billing cap. The deadline and Job timeout limit exposure. If a run stops, inspect Job status in Nebius before restarting. Reuse the same run ID and settings to resume. If cancellation fails, cancel the active Job with `nebius ai job cancel <job-id> --async`.

## Lessons and evidence

| Lesson | Notebook | Purpose |
| --- | --- | --- |
| 3.1 | [Batch Jobs](code/nb-batch-jobs.ipynb) | Split work across Jobs |
| 3.2 | [Spot resume](code/nb-spot-resume.ipynb) | Recover after interruption |
| 3.3 | [Batch costs](code/nb-batch-costs.ipynb) | Compare cost per accepted image |
| 3.4 | [Run limits](code/nb-run-limits.ipynb) | Stop on limits |

Lesson notebooks default to safe mode. Lessons 3.1 and 3.2 need a live run unless you have a saved local replay. Set `HW3_LIVE=1` for those lessons. Lessons 3.3 and 3.4 open the free course replay, and use `LIVE = True` for a paid run. These lesson runs are optional for the separate homework driver and may create additional charges.

The driver saves local receipts under `code/runs/` and writes `summary.json` to the run's bucket prefix. After the run, inspect the report and copy it to `results/summary.json` for Git. Keep the raw receipts locally for verification. Use the measured wall time, peak parallel Jobs, estimated total cost and redraw count for Q1–Q4. The reported cost excludes storage and other fees.

Course code and example recordings originate from [DataTalksClub Module 3](https://github.com/DataTalksClub/production-ai-agents-for-media-generation/tree/main/03-batch-media-generation-at-scale/code). The personalized prompts, preflight and homework driver are local adaptations.

## Quality experiments

The original run stopped at 25/200 images with 1 PASS and 24 RETRY. The first Job timed out after saving three images, and the replacement generated the other 22 without redrawing the originals. The original fingerprints matched.

Two separate three-image prompt pilots also received 0/3 PASS each. The second pilot produced a cloud-only shape more often, but signatures, missing gifts and missing scarves remained. The pilots are experiments, and their images do not count toward the 200-order run.

See [results](results) for the original run and pilot reports. Estimated combined GPU and judge cost is approximately $1.45, excluding storage and other fees. No further batch was submitted after the quality checks. The full homework remains incomplete.

## Full-run continuation

The first production group stopped at 24% acceptance with a 40% floor. The continuation in `code/finish_hw3.py` records a revised 20% floor, ignores signatures, watermarks and lettering, and keeps the total estimated spending limit at $5. It reuses the saved orders, selects one gift per remaining order and preserves raw PNGs. The judge reviews cropped copies. Earlier and later policies differ, so acceptance totals require that caveat.

The continuation uses three sequential Spot Jobs for the remaining 147 orders, up to 49 per Job, with a 15-minute timeout. Reviews run with up to six concurrent requests. The continuation stops by 23:50 UTC or earlier on budget or quality limits. Earlier pilots and failed/cancelled Jobs are included in estimated cost. Cost is based on recorded time and token usage and excludes storage and other fees.

After the runner exits, run `python code/finalize_hw3.py` from this folder using the HW2 Python environment. It writes `results/summary.json` and `results/quiz-answers.md` from local receipts. Inspect the outcome and counts before submitting. Keep the raw run receipts locally for verification.
