"""HW3 continuation. Explicitly revised 20% quality floor, $5 total estimate cap."""
import asyncio, json, os, time
from datetime import datetime, timezone
from pathlib import Path
import batch_jobs, hw3_env
from batch_jobs import SpotBatch, read_rows, read_object
from module2 import live_judge, check_judge_account, review_once
from quality_run import prompt, clean
from spot_resume import job_info, cancel_and_wait, finished_time

ROOT=Path(__file__).resolve().parents[1]
RUNS=Path(__file__).resolve().parent/'runs'
RATE=2.313
LIMIT=datetime(2026,12,21,23,50,tzinfo=timezone.utc).timestamp()
def now(): return datetime.now(timezone.utc)
def save(p,x):
    t=p.with_suffix('.tmp'); t.write_text(json.dumps(x,indent=2)+'\n'); t.replace(p)
def load(p): return json.loads(p.read_text())
async def retry_info(j):
    for i in range(6):
        try: return await asyncio.to_thread(job_info,j)
        except RuntimeError:
            if i==5: raise
            await asyncio.sleep(min(2**i,15))

async def main():
    await check_judge_account()
    batch_jobs.JOB_TIMEOUT='15m'
    for attempt in range(8):
        try:
            batch=await asyncio.to_thread(SpotBatch,os.environ['BUCKET'],run_id='little-cloud-hw3-finish')
            break
        except RuntimeError:
            if attempt==7: raise
            print('Retrying Nebius connection',flush=True)
            await asyncio.sleep(min(2**attempt,15))
    prior=next(RUNS.glob('project-*/hw3*/little-cloud-hw3-quality'))
    q=load(prior/'quality-state.json')
    old=load(prior/'summary.json')
    original=load(ROOT/'results/little-cloud-hw3.json')
    pilot=load(next(RUNS.glob('project-*/hw3*/little-cloud-prompt-v3/pilot-report.json')))
    allorders=read_rows(ROOT/'assets/kids.csv')
    prior_ids=set(original['completed_before_interruption'])|set(original['generated_on_resume'])
    prior_ids.update(r['id'] for r in pilot['orders'])
    prior_ids.update(r['id'] for r in read_rows(prior/'group-01-retry.csv'))
    assert len(prior_ids)==53, len(prior_ids)
    remaining=[r.copy() for r in allorders if r['id'] not in prior_ids]
    gifts={r['id']:prompt(r) for r in remaining}
    groups=[remaining[i:i+49] for i in range(0,len(remaining),49)]
    base=old['estimated_total_cost_usd']
    path=batch.folder/'finish-state.json'
    state=load(path) if path.exists() else {'jobs':{},'reviews':{},'gifts':gifts,'base_cost':base,'rate':RATE,'quality_floor':0.20}
    assert state['gifts']==gifts and state['rate']==RATE and state['base_cost']==base
    save(path,state)
    def spent():
        return base+sum(j.get('seconds',0) for j in state['jobs'].values())*RATE/3600+sum(
            (r.get('tokens_in',0)*.1+r.get('tokens_out',0)*.3)/1e6 for r in state['reviews'].values())
    judge=live_judge()
    semaphore=asyncio.Semaphore(6)
    async def review(label,order):
        key=label+'/'+order['id']
        if key in state['reviews']: return
        async with semaphore:
            if time.time()>=LIMIT or spent()+.005>5: raise RuntimeError('budget or deadline')
            raw=await asyncio.to_thread(read_object,batch.s3,batch.bucket,
                f"{batch.prefix}/{label}/cards/{order['id']}/illustration.png")
            if raw is None: raise RuntimeError('Missing image '+key)
            data=clean(raw)
            folder=batch.folder/'cleaned'/label/order['id']
            folder.mkdir(parents=True,exist_ok=True)
            (folder/'illustration.png').write_bytes(data)
            brief=(f"Scene: {order['prompt']}\nMust show: a smiling blue cloud with pink cheeks, "
                   f"yellow scarf and {gifts[order['id']]}. Ignore signatures, watermarks and lettering.")
            for attempt in range(4):
                try:
                    r=await review_once(judge,brief,data,folder/'review.jsonl');break
                except Exception:
                    if attempt==3: raise
                    await asyncio.sleep(2**attempt)
            state['reviews'][key]=r
            save(path,state)
    outcome='completed'
    try:
        for i,group in enumerate(groups,1):
            label=f'group-{i:02d}'
            if label not in state['jobs']:
                # Reserve the complete Job timeout plus reviews before submitting.
                if time.time()>=LIMIT or spent()+15/60*RATE+len(group)*.002>5:
                    outcome='budget or deadline'; break
                job=await asyncio.to_thread(batch.submit,label,group)
                state['jobs'][label]={'id':job};save(path,state)
                print(label,job,flush=True)
            job=state['jobs'][label]
            if 'seconds' not in job:
                try:
                    while True:
                        info=await retry_info(job['id'])
                        if info['status']['state'] in batch_jobs.TERMINAL: break
                        elapsed=(now()-datetime.fromisoformat(info['metadata']['created_at'])).total_seconds()
                        if time.time()>=LIMIT or spent()+elapsed*RATE/3600>=5:
                            await asyncio.to_thread(cancel_and_wait,job['id'],label)
                            info=await retry_info(job['id']);break
                        await asyncio.sleep(5)
                finally:
                    info=await retry_info(job['id'])
                    if info['status']['state'] not in batch_jobs.TERMINAL:
                        await asyncio.to_thread(cancel_and_wait,job['id'],label)
                        info=await retry_info(job['id'])
                    try: end=await asyncio.to_thread(finished_time,batch,label,info)
                    except (ValueError,RuntimeError): end=now()
                    job.update(state=info['status']['state'],seconds=max(0,(end-datetime.fromisoformat(info['metadata']['created_at'])).total_seconds()))
                    save(path,state)
            if job.get('state')!='COMPLETED':
                outcome='job '+job.get('state','unknown');break
            results=await asyncio.gather(*(review(label,r) for r in group),return_exceptions=True)
            errors=[str(r) for r in results if isinstance(r,BaseException)]
            if errors: raise RuntimeError(errors[0])
            rate=sum(state['reviews'][label+'/'+r['id']]['verdict']=='PASS' for r in group)/len(group)
            print(label,'pass rate',rate,'estimated cost',round(spent(),3),flush=True)
            if rate<.20:
                outcome='minimum acceptance rate';break
    except BaseException as e:
        outcome='interrupted: '+str(e)
        raise
    finally:
        state['outcome']=outcome;save(path,state)
        first=await retry_info(original['job_ids'][0])
        start=datetime.fromisoformat(first['metadata']['created_at'])
        n=len(state['reviews'])
        report={'records':200,'completed_records':len(prior_ids)+sum(len(g) for i,g in enumerate(groups,1)
                    if state['jobs'].get(f'group-{i:02d}',{}).get('state')=='COMPLETED'),
            'outcome':outcome,'job_ids':list(dict.fromkeys(original['job_ids']+[pilot['job_id']]+old['job_ids']+
                        [j['id'] for j in state['jobs'].values()])),
            'peak_parallel_jobs':1,'actual_wall_min':round((now()-start).total_seconds()/60,3),
            'total_cost_usd':round(spent(),6),'accepted_illustrations':None,
            'reviewed_illustrations':len(prior_ids)+n,
            'completed_before_interruption':original['completed_before_interruption'],
            'generated_on_resume':original['generated_on_resume'],
            'regenerated_count':original['regenerated_count'],
            'new_passes':sum(r['verdict']=='PASS' for r in state['reviews'].values()),
            'note':'New continuation uses a 20% quality floor after the earlier 40% gate stopped the run. Prior reviews used different policies. Accepted count requires reconciliation. Cost includes recorded earlier pilots and estimated Job times; excludes storage.'}
        save(batch.folder/'summary.json',report)
        print('FINAL',json.dumps({k:v for k,v in report.items() if k!='job_ids'}),flush=True)

if __name__=='__main__': asyncio.run(main())
