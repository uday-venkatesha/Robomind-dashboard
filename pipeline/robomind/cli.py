from __future__ import annotations
import argparse, csv, shutil, sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from .core import read, save, validate_episode, Analysis

def load(root):
    manifest=root/'manifest.json'
    ids=read(manifest)['episode_ids'] if manifest.exists() else [p.stem for p in sorted((root/'episodes').glob('*.json'))]
    return [read(root/'episodes'/f'{i}.json') for i in ids]

def recommendations(episodes):
    groups=defaultdict(list)
    for e in episodes: groups[e['task']].append(e)
    rows=[]
    for task,eps in groups.items():
        failures=sum(e['reviewed'] and e['label']=='failure' for e in eps)
        successes=sum(e['reviewed'] and e['label']=='success' for e in eps)
        rows.append({'task':task,'count':len(eps),'reviewed_failures':failures,'reviewed_successes':successes,
            'reason':f'Review {len(eps)} recordings and annotate task intent before making recollection decisions.' if not any(e['reviewed'] for e in eps) else f'{failures} reviewed failures and {successes} successes. Inspect failure evidence and collect successful examples of the same task where coverage is low.',
            'episode_ids':[e['id'] for e in eps]})
    return sorted(rows,key=lambda r:(-r['reviewed_failures'],r['reviewed_successes'],r['task']))

def export_demo(root,out,experiment):
    episodes=load(root); seen=set()
    for ep in episodes:
        validate_episode(ep)
        if ep['content_hash'] in seen: raise ValueError('Duplicate episode content')
        seen.add(ep['content_hash'])
        for m in ep['media']:
            for key in ('path','poster'):
                dst=out/m[key];dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(root/m[key],dst)
    evaluation=read(experiment/'evaluation.json') if (experiment/'evaluation.json').exists() else {'status':'pending','reason':'Human outcome review and a grouped held-out evaluation have not been completed. No benchmark scores are claimed.'}
    if (experiment/'predictions.json').exists():
        predictions=read(experiment/'predictions.json')
        for ep in episodes: ep['predictions']=predictions.get(ep['id'],{})
    save(out/'manifest.json',{'schema_version':1,'title':'RoboMind Explorer','status':'real-data pilot','generated_at':datetime.now(timezone.utc).isoformat(),
        'episodes':episodes,'evaluation':evaluation,'recommendations':recommendations(episodes),
        'attribution':'DROID · Khazatsky et al. (2024) · LeRobot conversion: jnogga · CC BY 4.0. Clips resized; telemetry derived.'})
    save(out/'analysis.schema.json',Analysis.model_json_schema())

def main():
    p=argparse.ArgumentParser(description='RoboMind reproducible demonstration pipeline')
    p.add_argument('--data',type=Path,default=Path('data')); sub=p.add_subparsers(dest='command',required=True)
    ing=sub.add_parser('ingest');ing.add_argument('--count',type=int,default=20);ing.add_argument('--max-gb',type=float,default=2);ing.add_argument('--selection',type=Path)
    sub.add_parser('validate')
    an=sub.add_parser('analyze');an.add_argument('--budget',type=float,default=25)
    ev=sub.add_parser('evaluate');ev.add_argument('--out',type=Path,default=Path('artifacts/experiment-001'))
    ex=sub.add_parser('export-demo');ex.add_argument('--out',type=Path,default=Path('web/public/data'));ex.add_argument('--experiment',type=Path,default=Path('artifacts/experiment-001'))
    rv=sub.add_parser('review');rv.add_argument('--csv',type=Path,required=True);rv.add_argument('--apply',action='store_true')
    args=p.parse_args()
    try:
        if args.command=='ingest':
            from .ingest import ingest
            print(f'Imported {len(ingest(args.data,args.count,args.max_gb,read(args.selection) if args.selection else None))} episodes')
        elif args.command=='validate':
            episodes=load(args.data)
            for e in episodes: validate_episode(e)
            print(f'Validated {len(episodes)} episodes')
        elif args.command=='analyze':
            from .vision import analyze
            episodes=load(args.data)
            for e in episodes:
                if not e.get('task_available'): print(f"Skipping {e['id']}: task intent must be annotated first");continue
                e['analysis']=analyze(e,args.data,args.data/'analysis-cache',min(args.budget,25));save(args.data/'episodes'/f"{e['id']}.json",e)
        elif args.command=='evaluate':
            from .evaluation import evaluate
            print(evaluate(load(args.data),args.out))
        elif args.command=='export-demo': export_demo(args.data,args.out,args.experiment);print(f'Exported {args.out}')
        elif args.command=='review':
            episodes=load(args.data)
            if not args.apply:
                args.csv.parent.mkdir(parents=True,exist_ok=True)
                with args.csv.open('w') as f:
                    writer=csv.DictWriter(f,fieldnames=['id','task','label','reviewer','notes']);writer.writeheader()
                    for e in episodes: writer.writerow({'id':e['id'],'task':e['task'] if e.get('task_available') else '', 'label':'','reviewer':'','notes':''})
            else:
                rows={r['id']:r for r in csv.DictReader(args.csv.open())}; updates=[]
                for e in episodes:
                    r=rows.get(e['id'])
                    if not r or not r['label']: continue
                    if r['label'] not in ('success','failure','unknown') or not r['reviewer'].strip(): raise ValueError('Review requires a valid label and reviewer')
                    e.update(label=r['label'],reviewed=True,reviewer=r['reviewer'],review_notes=r['notes'])
                    if r['task'].strip():
                        from .ingest import family
                        if e['task']!=r['task'].strip(): e.pop('analysis',None)
                        e.update(task=r['task'].strip(),task_available=True,family=family(r['task']))
                    updates.append(e)
                for e in updates: save(args.data/'episodes'/f"{e['id']}.json",e)
                print(f'Applied {len(updates)} reviewed annotations')
    except Exception as ex: print(f'Error: {ex}',file=sys.stderr);sys.exit(1)

if __name__=='__main__': main()
