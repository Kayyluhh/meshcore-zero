"""Narrow transient root helper: autosuspend ONLY the internal 0fe6:9900 chip.

No arbitrary paths/commands, services, boot rules, radio or USB unbinding.
"""
import fcntl
import json
import os
from pathlib import Path
import re
import signal
import sys

ROOT=Path('/var/cache/meshcore-zero-power-usb')
DEVICES=Path('/sys/bus/usb/devices')

def chips(root=DEVICES):
    result=[]
    if not root.exists():return result
    for p in root.iterdir():
        if not re.fullmatch(r'[0-9]+-[0-9]+(?:\.[0-9]+)*',p.name):continue
        try:
            if p.joinpath('idVendor').read_text().strip()=='0fe6' and p.joinpath('idProduct').read_text().strip()=='9900':result.append(p)
        except OSError:pass
    return result

class USBLease:
    def __init__(self,root=ROOT,devices=DEVICES):self.root=root;self.devices=devices;self.journal=root/'usb.json';self.fd=None
    def __enter__(self):
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        if self.root.is_symlink() or self.root.stat().st_uid!=os.geteuid():raise RuntimeError('Unsafe USB recovery directory')
        self.root.chmod(0o755)  # Records remain root-readable only; permit detecting pending recovery.
        self.fd=os.open(self.root/'lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
        try:fcntl.flock(self.fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BaseException:os.close(self.fd);raise RuntimeError('USB power lease already active') from None
        return self
    def save(self,rows):
        fd=os.open(self.root/'usb.tmp',os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'w') as f:json.dump(rows,f);f.flush();os.fsync(f.fileno())
        os.replace(self.root/'usb.tmp',self.journal)
        fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    def recover(self):
        if not self.journal.exists():return
        rows=json.loads(self.journal.read_text());current={p.name:p for p in chips(self.devices)}
        for row in rows:
            p=current.get(row['device'])
            if row.get('value') not in ('on','auto'):raise RuntimeError('Invalid USB record')
            if p and p.joinpath('devnum').read_text().strip()==row['number']:
                p.joinpath('power/control').write_text(row['value'])
        self.journal.unlink()
    def enable(self):
        self.recover();rows=[]
        for p in chips(self.devices):
            value=p.joinpath('power/control').read_text().strip()
            if value not in ('on','auto'):raise RuntimeError('Unknown USB power state')
            if value=='on':rows.append({'device':p.name,'number':p.joinpath('devnum').read_text().strip(),'value':value})
        if rows:
            self.save(rows)
            for row in rows:self.devices.joinpath(row['device'],'power/control').write_text('auto')
    def __exit__(self,*_):
        try:self.recover()
        finally:os.close(self.fd)

def main():
    if os.geteuid()!=0 or sys.argv[1:] not in (['hold'],['recover']):raise SystemExit(1)
    def stop(*_):raise SystemExit(0)
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    with USBLease() as lease:
        if sys.argv[1]=='recover':lease.recover();return
        lease.enable();print('enabled',flush=True)
        # sudo may use cached authorization and leave its password line unread.
        # Only EOF ends the lease; never interpret stdin as a command.
        while sys.stdin.buffer.readline():pass

if __name__=='__main__':main()
