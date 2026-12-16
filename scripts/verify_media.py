"""Decode every exported camera clip and verify synchronization within one frame."""
import json, subprocess
from pathlib import Path
import imageio_ffmpeg
root=Path('web/public/data');manifest=json.loads((root/'manifest.json').read_text());checked=0
for ep in manifest['episodes']:
    for media in ep['media']:
        r=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-i',str(root/media['path']),'-progress','pipe:1','-f','null','-'],capture_output=True,text=True,check=True,timeout=60)
        frames=[int(l.split('=')[1]) for l in r.stdout.splitlines() if l.startswith('frame=')]
        if not frames or abs(frames[-1]-len(ep['telemetry']))>1:raise RuntimeError(f"Frame alignment failure: {ep['id']} {media['camera']}")
        checked+=1
print(f'Decoded {checked} clips; frame counts match telemetry within one source frame.')
