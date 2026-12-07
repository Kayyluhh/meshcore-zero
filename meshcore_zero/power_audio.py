"""Park only the launcher's audio stream; modeled on cz-battery-saver (MIT)."""
import json
import os
from pathlib import Path
import subprocess

SINK='meshcore_zero_low_power'
LAUNCHER='/usr/share/APPLaunch/bin/M5CardputerZero-APPLaunch'

def pactl(*args):
    env={**os.environ,'LC_ALL':'C','XDG_RUNTIME_DIR':f'/run/user/{os.getuid()}'}
    result=subprocess.run(['pactl',*args],capture_output=True,text=True,timeout=10,env=env)
    if result.returncode:raise RuntimeError('Audio routing unavailable')
    return result.stdout.strip()

def listing(kind):return json.loads(pactl('-f','json','list',kind))

def launcher_stream(stream):
    pid=str(stream.get('properties',{}).get('application.process.id',''))
    if not pid.isdigit():return False
    try:return os.readlink(f'/proc/{pid}/exe')==LAUNCHER
    except OSError:return False

class AudioLease:
    def __init__(self,root):self.path=Path(root)/'audio.json'
    def save(self,data):
        tmp=self.path.with_suffix('.tmp')
        fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'w') as f:json.dump(data,f);f.flush();os.fsync(f.fileno())
        os.replace(tmp,self.path)
    def enable(self):
        self.recover()
        streams=[s for s in listing('sink-inputs') if launcher_stream(s)]
        names={s['index']:s['name'] for s in listing('sinks')}
        records=[{'index':s['index'],'pid':str(s['properties']['application.process.id']),'sink':names[s['sink']]}
                 for s in streams if s.get('sink') in names and names[s['sink']]!=SINK]
        if not records:return
        self.save(records)  # Record routing before any stream is moved.
        if SINK not in names.values():pactl('load-module','module-null-sink',f'sink_name={SINK}')
        for row in records:pactl('move-sink-input',str(row['index']),SINK)
    def recover(self):
        if not self.path.exists():return
        records=json.loads(self.path.read_text())
        sinks={s['index']:s['name'] for s in listing('sinks')}
        streams={s['index']:s for s in listing('sink-inputs')}
        for row in records:
            stream=streams.get(row['index'])
            if not stream or str(stream.get('properties',{}).get('application.process.id'))!=row['pid']:continue
            if sinks.get(stream.get('sink'))!=SINK:continue
            target=row['sink'] if row['sink'] in sinks.values() else next((s for s in sinks.values() if s!=SINK),None)
            if not target:raise RuntimeError('Previous audio sink unavailable')
            pactl('move-sink-input',str(row['index']),target)
        for line in pactl('list','short','modules').splitlines():
            fields=line.split('\t')
            if len(fields)>=3 and fields[1]=='module-null-sink' and f'sink_name={SINK}' in fields[2].split():pactl('unload-module',fields[0])
        self.path.unlink()
