import unittest
from types import SimpleNamespace
from unittest.mock import patch

from meshcore_zero import signal_log
from meshcore_zero.signal_log import SignalLog


def packet(kind=5, hops=1):
    return SimpleNamespace(get_payload_type=lambda: kind, get_path_hash_count=lambda: hops)


def backend(crc=0, noise=-107.0, running=True):
    return SimpleNamespace(engine=SimpleNamespace(is_running=running),
                           radio=SimpleNamespace(crc_error_count=crc, get_noise_floor=lambda: noise))


class SignalLogTests(unittest.TestCase):
    def test_bounds(self):
        log = SignalLog()
        with patch.object(signal_log.time, 'time') as clock:
            for i in range(700):
                clock.return_value = i * 60
                log.packet(packet(), 40, -90, 1)
        self.assertEqual((len(log.packets), len(log.minutes)), (signal_log.PACKETS, signal_log.MINUTES))
        for i in range(20):
            log.mark(f'spot {i}', backend())
        self.assertEqual(len(log.spots), signal_log.SPOTS)

    def test_implausible_readings_are_ignored(self):
        log = SignalLog()
        for rssi, snr in ((0, 99), (float('nan'), float('inf')), (None, None), (True, 'x')):
            log.packet(packet(), 40, rssi, snr)
        self.assertEqual((log.spots[-1].packets, len(log.spots[-1].rssi), len(log.spots[-1].snr)), (4, 0, 0))

    def test_trace_path_is_not_hops(self):
        log = SignalLog()
        log.packet(packet(9, 4), 40, -90, 1)
        self.assertIsNone(log.packets[-1]['hops'])

    def test_errors_rate_and_spots(self):
        log, b = SignalLog(), backend(crc=10)
        with patch.object(signal_log.time, 'monotonic') as clock:
            clock.return_value = 0
            log.tick(b)  # Errors from before logging started are not counted.
            for rssi in (-100, -90, -80):
                log.packet(packet(), 40, rssi, 2)
            b.radio.crc_error_count = 11
            clock.return_value = 60
            log.mark(' Window ', b)
            first, second = (s.summary() for s in log.spots)
            self.assertEqual((first['seconds'], first['per_minute'], first['errors'], first['error_rate'], first['rssi'], first['noise']),
                             (60, 3.0, 1, 25.0, -90, -107.0))
            self.assertEqual((second['label'], second['packets'], second['per_minute'], second['error_rate']), ('Window', 0, None, None))
            b.radio.crc_error_count = 2  # Reinitialised radio.
            clock.return_value = 70
            log.tick(b)
            self.assertEqual(log.spots[-1].errors, 2)

    def test_statistics_failure_does_not_stop_reception(self):
        from meshcore_zero.radio import Backend
        fake = SimpleNamespace(signal=SimpleNamespace(packet=lambda *a: 1 / 0))
        with self.assertLogs('meshcore_zero.radio', 'ERROR'):
            Backend.log_signal(fake, None, 1, -90, 1)

    def test_offline_time_is_not_counted(self):
        log = SignalLog()
        with patch.object(signal_log.time, 'monotonic') as clock:
            for now, running in ((0, True), (10, True), (20, False), (500, True), (510, True)):
                clock.return_value = now
                log.tick(backend(running=running))
        self.assertEqual(log.spots[-1].seconds, 20)


if __name__ == '__main__':
    unittest.main()
