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
from batch_jobs import SpotBatch, read_rows, read_object
from PIL import Image
import io
from batch_costs import review_picture
from module2 import live_judge, check_judge_account, review_once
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
    batch=SpotBatch(os.environ['BUCKET'],run_id='little-cloud-prompt-v3')
    orders=[r for r in read_rows(Path('../assets/kids.csv')) if r['id'] in {'k40','k47','k79'}]
    for order in orders:
        order['prompt']=(
            "Watercolor children's picture book. A smiling pale blue fluffy sky cloud "
            "with pink cheeks and a bright yellow scarf tied around its base. "
            "The cloud is entirely soft vapor puffs, floating over a green meadow. "
            f"Beside the cloud is one recognizable {order['wishlist']}. "
            "Simple wide composition, soft pastel paint, clean blank paper edges."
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
        key=f"{batch.prefix}/pilot/cards/{order['id']}/illustration.png"
        raw=read_object(batch.s3,batch.bucket,key)
        if raw is None:
            raise RuntimeError(f"Missing image for {order['id']}")
        with Image.open(io.BytesIO(raw)) as im:
            im.load()
            w,h=im.size
            # Remove the outer 8% on each edge. Preserve the raw PNG separately.
            crop=im.crop((round(w*.08),round(h*.08),round(w*.92),round(h*.92)))
            buf=io.BytesIO()
            crop.save(buf,format="PNG")
        cleaned=buf.getvalue()
        target=batch.folder/'cleaned'/order['id']
        target.mkdir(parents=True,exist_ok=True)
        (target/'illustration.png').write_bytes(cleaned)
        brief=(f"Scene: {order['prompt']}\n"
               f"Must show: one fluffy blue cloud with a smiling face, pink cheeks, "
               f"a yellow scarf and a recognizable {order['wishlist']}.\n"
               "Must not show: readable lettering or signatures.")
        r=await review_once(judge,brief,cleaned,target/'review.jsonl')
        r['id']=order['id']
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
