"""Three-image prompt pilot. Submits one billable Spot Job when --execute is supplied."""
import argparse
import asyncio
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import batch_jobs
import hw3_env
from batch_jobs import SpotBatch, read_rows
from batch_costs import review_picture
from module2 import live_judge, check_judge_account
from spot_resume import job_info, cancel_and_wait, finished_time

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--execute',action='store_true')
    args=p.parse_args()
    if not args.execute:
        p.error('Use --execute to authorize the paid pilot')
    asyncio.run(run())

async def run():
    await check_judge_account()
    batch_jobs.JOB_TIMEOUT='10m'
    batch=SpotBatch(os.environ['BUCKET'],run_id='little-cloud-prompt-v2')
    orders=read_rows(Path('../assets/kids.csv'))[28:31]
    for order in orders:
        order['prompt']=(
            "Watercolor picture book painting, wide view of a blue sky and meadow. "
            "A small fluffy blue sky cloud has a smiling face and pink cheeks. "
            "A yellow scarf is tied around the bottom edge of the cloud. "
            f"Near the cloud is {order['wishlist']}. "
            "The cloud is made entirely of soft puffs of vapor. "
            "Simple clean composition, unmarked paper edges."
        )
    job=batch.submit('pilot',orders)
    print('Pilot Job:',job,flush=True)
    try:
        while True:
            info=job_info(job)
            state=info['status']['state']
            if state in batch_jobs.TERMINAL: break
            created=datetime.fromisoformat(info['metadata']['created_at'])
            if (datetime.now(timezone.utc)-created).total_seconds()>650:
                cancel_and_wait(job,'pilot')
                raise RuntimeError('Pilot timeout')
            time.sleep(5)
    finally:
        if job_info(job)['status']['state'] not in batch_jobs.TERMINAL:
            cancel_and_wait(job,'pilot')
    if state!='COMPLETED':
        raise RuntimeError(f'Pilot ended: {state}')
    judge=live_judge()
    reviews=[]
    for order in orders:
        brief=(f"Scene: {order['prompt']}\n"
               f"Must show: a blue fluffy cloud with a smiling face, pink cheeks, "
               f"a yellow scarf at its lower edge, and {order['wishlist']}. "
               "The cloud has no human body or limbs.\n"
               "Must not show: readable lettering or signatures.")
        r=await review_picture(batch,'pilot',job,order,judge,brief=brief)
        reviews.append(r)
        print(order['id'],r['verdict'],r.get('reasons'),flush=True)
    try:
        end=finished_time(batch,'pilot',info)
    except (ValueError,RuntimeError):
        end=datetime.now(timezone.utc)
    seconds=(end-datetime.fromisoformat(info['metadata']['created_at'])).total_seconds()
    cost=seconds/3600*2.015+sum(r.get('tokens_in',0)*.1+r.get('tokens_out',0)*.3 for r in reviews)/1e6
    report={'job_id':job,'estimated_cost_usd':cost,'reviews':reviews,'orders':orders}
    (batch.folder/'pilot-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Estimated pilot cost:',cost,flush=True)

if __name__=='__main__': main()
