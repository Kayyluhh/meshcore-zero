"""Bounded, read-only local GPSD JSON watch; never configure a receiver/service."""
import asyncio
from collections import deque
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import time

MAX_LINE = 16384


class GPSDNoCAP(OSError):
    """GPSD explicitly reports that it is not monitoring this CAP's UART."""


class GPSDInput:
    gpsd = True

    def __init__(self, reader, writer):
        self.reader, self.writer = reader, writer
        self.pending = deque(maxlen=64)
        self.failed = False
        self.task = asyncio.create_task(self.receive())

    @classmethod
    async def connect(cls, host='127.0.0.1', port=2947):
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port, limit=MAX_LINE), 2)
        try:
            writer.write(b'?DEVICES;\n')
            await asyncio.wait_for(writer.drain(), 2)
            async def devices():
                for _ in range(32):
                    line = await reader.readline()
                    if not line or len(line)>MAX_LINE:raise OSError('GPSD disconnected')
                    try:data=json.loads(line)
                    except (ValueError,UnicodeError):continue
                    if not isinstance(data,dict):continue
                    if data.get('class')=='VERSION' and data.get('proto_major')!=3:
                        raise OSError('Unsupported GPSD protocol')
                    if data.get('class')=='DEVICES':
                        entries=data.get('devices')
                        if not isinstance(entries,list):raise OSError('Invalid GPSD device list')
                        if not any(isinstance(d,dict) and cap_device(d.get('path')) for d in entries):
                            raise GPSDNoCAP('GPSD has no CAP receiver')
                        return
                raise OSError('No GPSD device list')
            await asyncio.wait_for(devices(), 2)
            writer.write(b'?WATCH={"enable":true,"json":true};\n')
            await asyncio.wait_for(writer.drain(), 2)
            return cls(reader, writer)
        except BaseException:
            writer.close()
            raise

    async def receive(self):
        try:
            while True:
                line = await asyncio.wait_for(self.reader.readline(), 30)
                if not line or len(line) > MAX_LINE:break
                try:data = json.loads(line)
                except (ValueError,UnicodeError):continue
                if not isinstance(data, dict):continue
                kind = data.get('class')
                if kind == 'VERSION' and data.get('proto_major') != 3:break
                if kind == 'ERROR':break
                if kind in ('TPV','SKY','DEVICE'):self.pending.append(data)
        except (OSError,ValueError,asyncio.TimeoutError):
            pass
        finally:
            self.failed = True
            self.writer.close()

    def read(self):
        if self.failed:raise OSError('GPSD disconnected')
        data = list(self.pending);self.pending.clear()
        return data

    def close(self):
        self.task.cancel()
        self.writer.close()
        self.pending.clear()


def cap_device(device):
    """Ignore other receivers in a multi-device GPSD stream."""
    if not isinstance(device,str):return False
    return device in ('/dev/serial0','/dev/ttyS0') or device == str(Path('/dev/serial0').resolve())


def feed(parser, data, now=None, wall=None):
    """Accept fresh CAP fixes only. GPSD can replay its last cached TPV on WATCH."""
    from .gps import Fix, FRESH_SECONDS
    now = time.monotonic() if now is None else now
    wall = time.time() if wall is None else wall
    if not isinstance(data,dict) or not cap_device(data.get('device')):return False
    kind = data.get('class')
    if kind == 'DEVICE':
        if data.get('activated') in (0,'0',False):parser.fix=None;parser.satellites=None
        return True
    if kind == 'SKY':
        sats=data.get('uSat')
        if sats is None and isinstance(data.get('satellites'),list):
            sats=sum(s.get('used') is True for s in data['satellites'] if isinstance(s,dict))
        if isinstance(sats,int) and not isinstance(sats,bool) and 0<=sats<=256:parser.satellites=sats
        return True
    if kind != 'TPV':return False
    mode=data.get('mode')
    if isinstance(mode,bool) or mode not in (2,3):
        parser.fix=None
        return True
    try:
        lat,lon=data['lat'],data['lon']
        if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in (lat,lon)):return False
        if not -90<=lat<=90 or not -180<=lon<=180:return False
        stamp=datetime.fromisoformat(data['time'].replace('Z','+00:00'))
        if stamp.tzinfo is None:return False
        age=wall-stamp.astimezone(timezone.utc).timestamp()
        if not -5<=age<=FRESH_SECONDS:return False
    except (KeyError,ValueError,TypeError,AttributeError,OverflowError):return False
    parser.fix=parser.last_fix=Fix(lat,lon,now-max(0,age))
    parser.sentences+=1
    return True
