"""Continue HW3 with the tested crop and one selected gift per order.
Run with --execute to submit paid Jobs. Raw images and earlier runs are preserved.
"""
import argparse
import asyncio
import hashlib
import io
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image
import batch_jobs
import hw3_env
from batch_jobs import SpotBatch, read_rows, read_object
from module2 import check_judge_account, live_judge, review_once
from spot_resume import job_info as raw_job_info, cancel_and_wait, finished_time, fingerprints

ROOT = Path(__file__).resolve().parents[1]
RATE = 2.015
BUDGET = 5.0
TIMEOUT = 10
MIN_PASS = .4

def job_info(job_id):
    for attempt in range(6):
        try:
            return raw_job_info(job_id)
        except RuntimeError:
            if attempt == 5:
                raise
            time.sleep(min(2 ** attempt, 15))

def now():
    return datetime.now(timezone.utc)

def save(path, obj):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,indent=2)+'\n')
    tmp.replace(path)

def prompt(order):
    gift=order['wishlist'].split(',')[0].strip()
    order['prompt']=(
        "Watercolor children's picture book. A smiling pale blue fluffy sky cloud "
        "with pink cheeks and a bright yellow scarf tied around its base. "
        "The cloud is entirely soft vapor puffs, floating over a green meadow. "
        f"Beside the cloud is one recognizable {gift}. "
        "Simple wide composition, soft pastel paint, clean blank paper edges."
    )
    return gift

def clean(raw):
    with Image.open(io.BytesIO(raw)) as im:
        im.load()
        w,h=im.size
        cropped=im.crop((round(w*.08),round(h*.08),round(w*.92),round(h*.92)))
        out=io.BytesIO()
        cropped.save(out,format='PNG')
        return out.getvalue()

async def run():
    await check_judge_account()
    batch_jobs.JOB_TIMEOUT=f'{TIMEOUT}m'
    batch=SpotBatch(os.environ['BUCKET'],run_id='little-cloud-hw3-quality')
    previous=ROOT/'results'
    original=json.loads((previous/'little-cloud-hw3.json').read_text())
    pilots=[json.loads((previous/f'{n}.json').read_text()) for n in
            ('little-cloud-prompt-pilot','little-cloud-prompt-v2')]
    pilot_folder=next((Path(__file__).parent/'runs').glob(
        'project-*/hw3*/little-cloud-prompt-v3'))
    pilot=json.loads((pilot_folder/'pilot-report.json').read_text())
    base_cost=original['total_cost_usd']+sum(p['estimated_cost_usd'] for p in pilots+[pilot])
    orders=read_rows(ROOT/'assets/kids.csv')
    preserved=set(original['completed_before_interruption']) | set(original['generated_on_resume'])
    pilot_ids={r['id'] for r in pilot['orders']}
    assert len(preserved)==25 and len(pilot_ids)==3 and not preserved & pilot_ids
    remaining=[r.copy() for r in orders if r['id'] not in preserved|pilot_ids]
    selections={r['id']:prompt(r) for r in remaining}
    groups=[remaining[i:i+25] for i in range(0,len(remaining),25)]
    statefile=batch.folder/'quality-state.json'
    if statefile.exists():
        state=json.loads(statefile.read_text())
    else:
        state={'started':now().isoformat(),'jobs':{},'reviews':{},'base_cost_usd':base_cost,
               'selected_gifts':selections,'outcome':'in_progress'}
        save(statefile,state)
    if state['selected_gifts']!=selections or state['base_cost_usd']!=base_cost:
        raise RuntimeError('Run inputs changed. Inspect saved state before resuming.')
    judge=live_judge()
    deadline=datetime(2026,12,21,23,45,tzinfo=timezone.utc).timestamp()
    def spent():
        return base_cost+sum(j.get('seconds',0) for j in state['jobs'].values())*RATE/3600+sum(
            (r.get('tokens_in',0)*.1+r.get('tokens_out',0)*.3)/1e6 for r in list(state['reviews'].values())+list(state.get('legacy_reviews',{}).values()))
    def stop(reason):
        state['outcome']=reason
        save(statefile,state)
    try:
        for index, group in enumerate(groups,1):
            label=f'group-{index:02d}'
            if label in state['jobs'] and state['jobs'][label].get('state') in {
                'CANCELLED','CANCELED','FAILED','ERROR'
            }:
                label += '-retry'
            if label not in state['jobs']:
                if time.time()>=deadline or spent()+TIMEOUT/60*RATE+len(group)*.001>BUDGET:
                    stop('budget or deadline'); break
                job=batch.submit(label,group)
                state['jobs'][label]={'id':job}
                save(statefile,state)
                print(label,job,flush=True)
            job=state['jobs'][label]
            if 'seconds' not in job:
                try:
                    while True:
                        info=job_info(job['id'])
                        if info['status']['state'] in batch_jobs.TERMINAL: break
                        if (time.time()>=deadline or spent()+
                           (now()-datetime.fromisoformat(info['metadata']['created_at'])).total_seconds()*RATE/3600>=BUDGET):
                            cancel_and_wait(job['id'],label)
                            info=job_info(job['id'])
                            break
                        time.sleep(5)
                finally:
                    info=job_info(job['id'])
                    if info['status']['state'] not in batch_jobs.TERMINAL:
                        cancel_and_wait(job['id'],label)
                        info=job_info(job['id'])
                try: end=finished_time(batch,label,info)
                except (RuntimeError,ValueError): end=now()
                job.update(state=info['status']['state'],seconds=max(0,(end-datetime.fromisoformat(info['metadata']['created_at'])).total_seconds()))
                save(statefile,state)
            if job['state']!='COMPLETED':
                stop('job '+job['state']); break
            for order in group:
                key=f"{label}/{order['id']}"
                if key in state['reviews']: continue
                if time.time()>=deadline or spent()+.001>BUDGET:
                    stop('budget or deadline'); return
                raw=read_object(batch.s3,batch.bucket,f"{batch.prefix}/{label}/cards/{order['id']}/illustration.png")
                if raw is None: raise RuntimeError('Missing '+key)
                cleaned=clean(raw)
                folder=batch.folder/'cleaned-no-watermark-check'/label/order['id']
                folder.mkdir(parents=True,exist_ok=True)
                (folder/'illustration.png').write_bytes(cleaned)
                brief=(f"Scene: {order['prompt']}\nMust show: a smiling blue cloud with pink cheeks, "
                       f"yellow scarf and {selections[order['id']]}.\n"
                       "Ignore signatures, watermarks and lettering when deciding PASS or RETRY.")
                review=await review_once(judge,brief,cleaned,folder/'review.jsonl')
                state['reviews'][key]=review
                save(statefile,state)
            verdicts=[state['reviews'][f"{label}/{r['id']}"]['verdict'] for r in group]
            rate=verdicts.count('PASS')/len(verdicts)
            print(label,'pass rate',rate,'estimated spend',round(spent(),3),flush=True)
            if rate<MIN_PASS:
                stop('minimum acceptance rate'); break
        else:
            stop('completed')
    except BaseException:
        stop('interrupted or error')
        raise
    finally:
        summary={'outcome':state['outcome'],'records':200,
                 'previous_completed':len(preserved),'pilot_completed':len(pilot_ids),
                 'new_reviews':len(state['reviews']),
                 'new_passes':sum(r['verdict']=='PASS' for r in state['reviews'].values()),
                 'job_ids':[j['id'] for j in state['jobs'].values()],
                 'peak_parallel_jobs':1,'estimated_total_cost_usd':round(spent(),6),
                 'original_run':original,'pilot_cost_usd':round(base_cost-original['total_cost_usd'],6),
                 'started':state['started'],'ended':now().isoformat(),
                 'note':'Includes prior pilots. Original 25 preserved. Cropped outputs reviewed; selected gifts recorded in quality-state.json.'}
        save(batch.folder/'summary.json',summary)
        print(json.dumps({k:v for k,v in summary.items() if k!='original_run'},indent=2),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--execute',action='store_true')
    if not p.parse_args().execute: p.error('--execute required for paid Jobs')
    asyncio.run(run())
