"""Prepare submission artifacts from the saved continuation state. No cloud calls."""
import json
from pathlib import Path

root=Path(__file__).resolve().parents[1]
runs=Path(__file__).resolve().parent/'runs'
folder=next(runs.glob('project-*/hw3*/little-cloud-hw3-finish'))
read=lambda p:json.loads(p.read_text())
state=read(folder/'finish-state.json')
report=read(folder/'summary.json')
old=read(root/'results/little-cloud-hw3.json')
pilot=read(next(runs.glob('project-*/hw3*/little-cloud-prompt-v3/pilot-report.json')))
prior=read(root/'results/little-cloud-quality-no-watermark.json')
p1=read(root/'results/little-cloud-prompt-pilot.json')
p2=read(root/'results/little-cloud-prompt-v2.json')
report['job_ids']=list(dict.fromkeys(report['job_ids']+[p1['job_id'],p2['job_id']]))
report['accepted_illustrations']=(old['accepted_illustrations']+
    sum(r['verdict']=='PASS' for r in pilot['reviews'])+prior['new_passes']+
    sum(r['verdict']=='PASS' for r in state['reviews'].values()))
report['note']+=' Acceptance counts combine the original, pilot and revised judge policies. Separate pilots are included in cost. The redraw count refers to the original interruption recovery.'
report.pop('original_run',None)
out=root/'results'
(out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
(out/'quiz-answers.md').write_text(f"""# HW3 quiz answers

- Q1: {report['actual_wall_min']} minutes (first submission through recorded outcome, including waits).
- Q2: {report['peak_parallel_jobs']}.
- Q3: ${report['total_cost_usd']:.2f} estimated (GPU time and judge tokens).
- Q4: {report['regenerated_count']} for the original recovery.

Outcome: {report['outcome']}. {report['completed_records']}/200 distinct candidate orders saved.
See summary.json for scope and cost assumptions.
""")
print('Prepared',out/'summary.json','and',out/'quiz-answers.md')
