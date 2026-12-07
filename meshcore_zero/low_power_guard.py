"""Unprivileged Wi-Fi lease. Pipe EOF restores after normal exit or parent crash."""
import fcntl
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import tempfile


def wifi(value=None):
    args=['nmcli','--wait','10','radio','wifi']
    if value is not None:args.append('on' if value else 'off')
    result=subprocess.run(args,stdin=subprocess.DEVNULL,capture_output=True,timeout=15,
                          env={**os.environ,'LC_ALL':'C'})
    if result.returncode:raise RuntimeError('Wi-Fi control unavailable')
    if value is None:
        state=result.stdout.decode().strip()
        if state not in ('enabled','disabled'):raise RuntimeError('Cannot read Wi-Fi state')
        return state=='enabled'


class Lease:
    def __init__(self, directory, radio=wifi):
        self.root=Path(directory);self.radio=radio;self.fd=None
        self.journal=self.root/'wifi.json'
    def __enter__(self):
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        info=self.root.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid():raise RuntimeError('Unsafe recovery directory')
        self.root.chmod(0o700)
        self.fd=os.open(self.root/'lease.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
        try:fcntl.flock(self.fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BaseException:os.close(self.fd);self.fd=None;raise RuntimeError('Low power mode is already active') from None
        return self
    def sync(self):
        fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    def recover(self):
        if not self.journal.exists():return
        fd=os.open(self.journal,os.O_RDONLY|os.O_NOFOLLOW)
        with os.fdopen(fd) as source:data=json.load(source)
        if data!={'restore_wifi':True}:raise RuntimeError('Invalid recovery record')
        self.radio(True)
        if not self.radio():raise RuntimeError('Wi-Fi restoration failed')
        self.journal.unlink();self.sync()
    def enable(self):
        self.recover()
        if not self.radio():return  # Already off: never enable it on exit.
        fd,name=tempfile.mkstemp(prefix='wifi-',dir=self.root)
        try:
            with os.fdopen(fd,'w') as target:
                json.dump({'restore_wifi':True},target);target.flush();os.fsync(target.fileno())
            os.replace(name,self.journal);self.sync()  # Durable BEFORE changing the radio.
        finally:
            if os.path.exists(name):os.unlink(name)
        self.radio(False)
        if self.radio():raise RuntimeError('Wi-Fi did not turn off')
    def __exit__(self,*exc):
        try:self.recover()
        finally:
            if self.fd is not None:os.close(self.fd);self.fd=None


def main():
    root=Path(os.environ.get('XDG_CACHE_HOME',str(Path.home()/'.cache')))/'meshcore-zero-power'
    def stop(*_):raise SystemExit(0)
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    try:
        from power_audio import AudioLease
        with Lease(root) as lease:
            audio=AudioLease(root)
            if sys.argv[1:] == ['recover']:audio.recover();lease.recover();return
            if sys.argv[1:] != ['hold']:raise RuntimeError('Invalid power operation')
            try:
                audio.enable()
                lease.enable()
                print('enabled',flush=True)
                # Only this app owns the write end. App SIGKILL produces EOF.
                sys.stdin.buffer.read(1)
            finally:audio.recover()
    except (Exception, SystemExit) as exc:
        if isinstance(exc,SystemExit) and exc.code==0:return
        raise SystemExit(1) from None

if __name__=='__main__':main()
