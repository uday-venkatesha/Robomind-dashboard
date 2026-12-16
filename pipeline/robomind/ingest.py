from __future__ import annotations
import hashlib, shutil, subprocess
from pathlib import Path
import numpy as np, pandas as pd, requests, imageio_ffmpeg
from .core import read, save, digest, observations, validate_episode

class Downloader:
    def __init__(self, root, max_gb=2): self.root=Path(root); self.limit=int(max_gb*1024**3); self.root.mkdir(parents=True,exist_ok=True)
    def get(self,url,path):
        path=Path(path)
        if path.exists(): return path
        path.parent.mkdir(parents=True,exist_ok=True)
        used=sum(p.stat().st_size for p in self.root.rglob('*') if p.is_file())
        with requests.get(url,stream=True,timeout=(20,120)) as r:
            r.raise_for_status(); size=int(r.headers.get('content-length',0))
            if used+size>self.limit: raise ValueError('Download cap exceeded; increase --max-gb only with sufficient disk')
            if shutil.disk_usage(self.root).free-size<2*1024**3: raise ValueError('Keep at least 2 GB disk free')
            tmp=path.with_suffix(path.suffix+'.partial')
            try:
                with tmp.open('wb') as f:
                    for chunk in r.iter_content(1024*1024):
                        used+=len(chunk)
                        if used>self.limit: raise ValueError('Download cap exceeded')
                        f.write(chunk)
                tmp.replace(path)
            finally:
                if tmp.exists(): tmp.unlink()
        return path

def family(task):
    t=task.lower()
    if any(k in t for k in ('pick','place','put','move')): return 'Pick & place'
    if any(k in t for k in ('drawer','open','close')): return 'Articulated objects'
    return 'Unannotated' if not task else 'Manipulation'

def normalize(frame):
    t=frame.timestamp.to_numpy(dtype=float); t=t-t[0]
    def column(name):
        return np.stack(frame[name].values).astype(float) if name in frame else None
    pos=column('observation.cartesian_position'); grip=column('observation.gripper_position'); action=column('action.cartesian_position')
    if pos is not None:
        xyz=pos[:,:3]; speed=np.linalg.norm(np.diff(xyz,axis=0),axis=1)/np.diff(t); speed=np.r_[0,speed]
    result=[]
    for i,ts in enumerate(t):
        result.append({'t':round(float(ts),5),'speed':float(speed[i]) if pos is not None else None,
            'gripper':float(grip[i].flat[0]) if grip is not None else None,
            'action_error':float(np.linalg.norm(action[i,:3]-pos[i,:3])) if action is not None and pos is not None else None,
            **{k:float(pos[i,j]) if pos is not None else None for j,k in enumerate(('x','y','z'))}})
    return result

def ingest(root,count=20,max_gb=2,selection=None):
    if count<2 or count%2: raise ValueError('--count must be a positive even number')
    if selection is not None:
        if not selection or any(v.get('outcome') not in ('success','failure') or not isinstance(v.get('episode_index'),int) or v['episode_index']<0 for v in selection): raise ValueError('Selection requires outcome and nonnegative integer episode_index')
        if len({(v['outcome'],v['episode_index']) for v in selection})!=len(selection): raise ValueError('Duplicate selection entries')
    root=Path(root); downloader=Downloader(root,max_gb); epdir=root/'episodes'; epdir.mkdir(parents=True,exist_ok=True)
    revisions=read(root/'revisions.json') if (root/'revisions.json').exists() else {}; failures=[]; all_eps=[]
    for outcome in ('success','failure'):
        repo=f'jnogga/droid_{outcome}'
        if repo not in revisions:
            r=requests.get(f'https://huggingface.co/api/datasets/{repo}',timeout=30);r.raise_for_status();revisions[repo]=r.json()['sha'];save(root/'revisions.json',revisions)
        rev=revisions[repo]; base=f'https://huggingface.co/datasets/{repo}/resolve/{rev}/'
        meta=downloader.get(base+'meta/episodes/chunk-000/file_000.parquet',root/'cache'/outcome/'episodes.parquet')
        rows=pd.read_parquet(meta)
        # Pilot is deterministic and storage-efficient; not a representative benchmark sample.
        chosen=rows.head(count//2) if selection is None else rows[rows.episode_index.isin([v['episode_index'] for v in selection if v['outcome']==outcome])]
        if selection is not None and len(chosen)!=sum(v['outcome']==outcome for v in selection): raise ValueError('Selection contains unknown episode IDs')
        for _,row in chosen.iterrows():
            ident=f"droid-{outcome[0]}-{int(row.episode_index):05d}"; target=epdir/f'{ident}.json'
            if target.exists(): all_eps.append(read(target)); continue
            try:
                print(f'Importing {ident}',flush=True)
                rel=f"data/chunk-{int(row['data/chunk_index']):03d}/file_{int(row['data/file_index']):03d}.parquet"
                source=downloader.get(base+rel,root/'cache'/outcome/rel)
                frame=pd.read_parquet(source,filters=[('episode_index','=',int(row.episode_index))])
                if len(frame)!=int(row.length): raise ValueError('Episode frame count mismatch')
                telemetry=normalize(frame); fps=float(row.fps); duration=len(frame)/fps
                task=str(row.task or '').strip().split('|')[0]; uuid=str(row.uuid)
                parts=uuid.split('+'); group='+'.join(parts[:2])+('+'+parts[-1][:10] if len(parts)>2 else '')
                media=[]
                for camera in ('left_external','wrist'):
                    prefix=f'videos/observation.images.{camera}'
                    rel=f"{prefix}/chunk-{int(row[prefix+'/chunk_index']):03d}/file_{int(row[prefix+'/file_index']):03d}.mp4"
                    src=downloader.get(base+rel,root/'cache'/outcome/rel)
                    dest=root/'media'/f'{ident}-{camera}.mp4'; dest.parent.mkdir(parents=True,exist_ok=True)
                    cmd=[imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-y','-ss',str(row[prefix+'/from_timestamp']),'-i',str(src),'-t',str(duration),'-vf','scale=640:-2','-an','-c:v','libx264','-preset','fast','-crf','28','-movflags','+faststart',str(dest)]
                    subprocess.run(cmd,check=True,capture_output=True)
                    poster=dest.with_suffix('.jpg');subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-y','-ss',str(min(1,duration/2)),'-i',str(dest),'-frames:v','1',str(poster)],check=True,capture_output=True)
                    media.append({'camera':camera,'path':str(dest.relative_to(root)),'poster':str(poster.relative_to(root))})
                ep={'id':ident,'task':task or 'Robot manipulation · task instruction unavailable','task_available':bool(task),'family':family(task),'duration':duration,'fps':fps,
                    'source_label':outcome,'label':'unknown','reviewed':False,'group':group,'uuid':uuid,'source_url':f'https://huggingface.co/datasets/{repo}/tree/{rev}',
                    'source_revision':rev,'content_hash':digest(telemetry),'media':media,'telemetry':telemetry}
                ep['observations']=observations(ep);validate_episode(ep)
                frame.to_parquet(epdir/f'{ident}.parquet',index=False);save(target,ep);all_eps.append(ep)
            except Exception as ex:
                failures.append({'id':ident,'error':str(ex)});print(f'Quarantined {ident}: {ex}',flush=True)
                if 'cap exceeded' in str(ex) or 'disk free' in str(ex): break
    save(root/'quarantine.json',failures)
    save(root/'manifest.json',{'schema_version':1,'sampling':'Deterministic storage-efficient pilot; not representative','revisions':revisions,'episode_ids':[e['id'] for e in all_eps]})
    if failures: raise ValueError(f'{len(failures)} episodes quarantined; valid partial import saved. See data/quarantine.json')
    return all_eps
