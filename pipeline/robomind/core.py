from __future__ import annotations
import hashlib, json, os, tempfile
from pathlib import Path
import numpy as np
from pydantic import BaseModel, Field, ConfigDict

class Evidence(BaseModel):
    model_config = ConfigDict(extra='forbid')
    timestamp: float = Field(ge=0)
    observation: str
    camera: str

class Analysis(BaseModel):
    model_config = ConfigDict(extra='forbid')
    outcome: str = Field(pattern='^(success|failure|unknown)$')
    failure_score: float | None = Field(default=None, ge=0, le=1)
    summary: str
    evidence: list[Evidence] = []
    hypotheses: list[str] = []

def save(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as f: json.dump(value, f, indent=2, allow_nan=False)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def read(path):
    return json.loads(Path(path).read_text())

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()

def validate_episode(ep):
    points = ep['telemetry']; t = np.array([p['t'] for p in points])
    if len(t) < 2 or not np.isfinite(t).all() or np.any(np.diff(t) <= 0):
        raise ValueError('Timestamps must be finite and strictly increasing')
    if t[0] < 0 or t[-1] > ep['duration'] + 1/ep['fps']:
        raise ValueError('Telemetry outside episode boundaries')
    for key in ('speed','gripper','x','y','z'):
        values = [p[key] for p in points if p.get(key) is not None]
        if not np.isfinite(values).all(): raise ValueError(f'Non-finite {key}')
    return True

FEATURES = ['duration','path_length','mean_speed','max_speed','speed_std','pause_fraction','gripper_transitions','gripper_range','mean_action_position_error']
def features(ep):
    p = ep['telemetry']; s = np.array([v['speed'] for v in p if v.get('speed') is not None])
    g = np.array([v['gripper'] for v in p if v.get('gripper') is not None])
    xyz = np.array([[v.get(k,np.nan) for k in ('x','y','z')] for v in p], dtype=float)
    path = float(np.linalg.norm(np.diff(xyz,axis=0),axis=1).sum()) if np.isfinite(xyz).all() else np.nan
    return [ep['duration'],path,float(s.mean()) if len(s) else np.nan,float(s.max()) if len(s) else np.nan,
            float(s.std()) if len(s) else np.nan,float((s<.01).mean()) if len(s) else np.nan,
            float((np.abs(np.diff(g))>.1).sum()) if len(g) else np.nan,float(np.ptp(g)) if len(g) else np.nan,
            float(np.mean([v['action_error'] for v in p if v.get('action_error') is not None])) if any(v.get('action_error') is not None for v in p) else np.nan]

def observations(ep):
    f = features(ep); result=[]
    if np.isfinite(f[3]):
        point=max((p for p in ep['telemetry'] if p.get('speed') is not None),key=lambda p:p['speed'])
        result.append({'timestamp':point['t'],'observation':f"Peak end-effector speed: {f[3]:.2f} m/s",'camera':'telemetry'})
    if np.isfinite(f[5]): result.append({'timestamp':0,'observation':f"{f[5]:.0%} of samples below 0.01 m/s. This alone does not establish failure.",'camera':'telemetry'})
    return result
