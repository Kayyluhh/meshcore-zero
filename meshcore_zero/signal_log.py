"""Bounded in-memory reception statistics. Never stores packet contents."""
import asyncio
import logging
from collections import OrderedDict, deque
import math
from statistics import median
import time

log = logging.getLogger(__name__)

PACKETS = 500
MINUTES = 180
SPOTS = 12
SAMPLES = 2000
TYPES = {0: 'Request', 1: 'Response', 2: 'Direct message', 3: 'Acknowledgement', 4: 'Advert',
         5: 'Channel message', 6: 'Channel data', 7: 'Anonymous request', 8: 'Path', 9: 'Trace',
         10: 'Multipart', 11: 'Control', 15: 'Custom'}


def number(value, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return round(float(value), 2) if low <= value <= high else None


def middle(values):
    return round(median(values), 1) if values else None


class Spot:
    def __init__(self, label):
        self.label, self.started = label, time.time()
        self.seconds = 0.0
        self.packets = self.errors = 0
        self.rssi, self.snr, self.noise = (deque(maxlen=SAMPLES) for _ in range(3))

    def summary(self):
        heard = self.packets + self.errors
        return {'label': self.label, 'started': self.started, 'seconds': round(self.seconds),
                'packets': self.packets, 'errors': self.errors,
                'per_minute': round(self.packets * 60 / self.seconds, 1) if self.seconds >= 30 else None,
                'error_rate': round(100 * self.errors / heard, 1) if heard else None,
                'rssi': middle(self.rssi), 'snr': middle(self.snr), 'noise': middle(self.noise)}


class SignalLog:
    def __init__(self):
        self.packets = deque(maxlen=PACKETS)
        self.minutes = OrderedDict()
        self.spots = deque([Spot('Since start')], maxlen=SPOTS)
        self.serial = 0
        self.crc_seen = None
        self.ticked = None

    def minute(self):
        key = int(time.time() // 60) * 60
        if key not in self.minutes:
            self.minutes[key] = [0, 0]
            while len(self.minutes) > MINUTES:
                self.minutes.popitem(last=False)
        return self.minutes[key]

    def packet(self, packet, size, rssi, snr):
        kind = packet.get_payload_type()
        rssi, snr = number(rssi, -200, -1), number(snr, -50, 50)
        self.serial += 1
        # A trace packet's path field carries signal readings rather than hops.
        self.packets.append({'id': self.serial, 'time': time.time(), 'type': TYPES.get(kind, 'Other'),
                             'hops': packet.get_path_hash_count() if kind != 9 else None,
                             'size': size, 'rssi': rssi, 'snr': snr})
        self.minute()[0] += 1
        spot = self.spots[-1]
        spot.packets += 1
        if rssi is not None:
            spot.rssi.append(rssi)
        if snr is not None:
            spot.snr.append(snr)

    def tick(self, backend):
        now = time.monotonic()
        radio = backend.radio
        if not (backend.engine and backend.engine.is_running and radio):
            self.ticked = self.crc_seen = None
            return
        spot = self.spots[-1]
        if self.ticked is not None:
            spot.seconds += now - self.ticked
        self.ticked = now
        count = getattr(radio, 'crc_error_count', None)
        if isinstance(count, int):
            new = count - self.crc_seen if self.crc_seen is not None else 0
            if new < 0:
                new = count  # The radio was reinitialised.
            self.crc_seen = count
            self.minute()[1] += new
            spot.errors += new
        noise = number(radio.get_noise_floor(), -150, -1)
        if noise is not None:
            spot.noise.append(noise)

    def mark(self, label, backend):
        label = label.strip()
        if not 1 <= len(label) <= 30 or not label.isprintable():
            raise ValueError('Name the spot with 1–30 characters')
        self.tick(backend)  # Credit elapsed time and errors to the previous spot.
        self.spots.append(Spot(label))

    def snapshot(self, backend):
        self.tick(backend)
        return {'now': time.time(), 'packets': list(self.packets),
                'minutes': [[k, *v] for k, v in self.minutes.items()],
                'spots': [spot.summary() for spot in self.spots]}


async def monitor(backend):
    while True:
        try:
            backend.signal.tick(backend)
        except Exception:
            log.exception('Signal statistics')
        await asyncio.sleep(5)
