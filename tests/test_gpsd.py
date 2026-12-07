import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock,patch
from meshcore_zero.gps import GPS,NMEA
from meshcore_zero.gpsd import GPSDInput,GPSDNoCAP,feed
from meshcore_zero.store import Store

WALL=1800000000

def tpv(**values):
    return dict({'class':'TPV','device':'/dev/ttyS0','mode':3,'lat':51.5,'lon':-.12,
        'time':datetime.fromtimestamp(WALL-2,timezone.utc).isoformat()},**values)

class ParserTests(unittest.TestCase):
    def test_fresh_coordinates_preserve_report_age_and_expire(self):
        p=NMEA();self.assertTrue(feed(p,tpv(),now=100,wall=WALL))
        self.assertEqual((p.fix.latitude,p.fix.longitude),(51.5,-.12))
        self.assertEqual(p.fix.updated,98)
        self.assertIsNotNone(p.fresh(113));self.assertIsNone(p.fresh(114))
        old=p.last_fix;feed(p,tpv(mode=1),now=101,wall=WALL)
        self.assertIsNone(p.fix);self.assertEqual(p.last_fix,old)

    def test_cached_bad_and_foreign_reports_cannot_create_a_fresh_fix(self):
        for changes in ({'time':'2000-01-01T00:00:00Z'},{'time':'2099-01-01T00:00:00Z'},
            {'time':None},{'time':'2026-01-01'},{'lat':True},{'lat':float('nan')},
            {'lat':91},{'lon':181},{'device':'/dev/ttyUSB0'},{'device':None},{'mode':True}):
            p=NMEA();feed(p,tpv(**changes),now=100,wall=WALL);self.assertIsNone(p.fresh(100))
        p=NMEA();data=tpv();del data['time'];self.assertFalse(feed(p,data,now=100,wall=WALL))

    def test_satellites_and_receiver_disconnect(self):
        p=NMEA();feed(p,{'class':'SKY','device':'/dev/serial0','uSat':8});self.assertEqual(p.satellites,8)
        feed(p,{'class':'SKY','device':'/dev/serial0','satellites':[{'used':True},{'used':False}]})
        self.assertEqual(p.satellites,1)
        feed(p,tpv(),now=100,wall=WALL)
        feed(p,{'class':'DEVICE','device':'/dev/ttyS0','activated':0})
        self.assertIsNone(p.fix);self.assertIsNone(p.satellites)

class ConnectionTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_socket_watch_partial_lines_and_disconnect(self):
        request=asyncio.Future();release=asyncio.Event();writers=[]
        async def serve(reader,writer):
            writers.append(writer)
            self.assertEqual(await reader.readline(),b'?DEVICES;\n')
            writer.write(b'{"class":"DEVICES","devices":[{"path":"/dev/ttyS0"}]}\n');await writer.drain()
            request.set_result(await reader.readline())
            writer.write(b'{"class":"VERSION","proto_major":3}\ninvalid json\n')
            wire=json.dumps(tpv()).encode()+b'\n';writer.write(wire[:30]);await writer.drain()
            await asyncio.sleep(.01);writer.write(wire[30:]);await writer.drain()
            await release.wait();writer.close();await writer.wait_closed()
        server=await asyncio.start_server(serve,'127.0.0.1',0)
        port=server.sockets[0].getsockname()[1]
        client=await GPSDInput.connect(port=port)
        try:
            self.assertEqual(await request,b'?WATCH={"enable":true,"json":true};\n')
            for _ in range(100):
                if client.pending:break
                await asyncio.sleep(.01)
            self.assertEqual(client.read()[0]['class'],'TPV')
            release.set()
            for _ in range(100):
                if client.failed:break
                await asyncio.sleep(.01)
            with self.assertRaises(OSError):client.read()
        finally:
            release.set();client.close();await asyncio.gather(client.task,return_exceptions=True)
            server.close();await server.wait_closed()
            for writer in writers:writer.close()

    async def test_unconfigured_daemon_can_trigger_safe_uart_fallback(self):
        async def serve(reader,writer):
            await reader.readline();writer.write(b'{"class":"DEVICES","devices":[]}\n')
            await writer.drain();writer.close();await writer.wait_closed()
        server=await asyncio.start_server(serve,'127.0.0.1',0)
        try:
            with self.assertRaises(GPSDNoCAP):await GPSDInput.connect(port=server.sockets[0].getsockname()[1])
        finally:server.close();await server.wait_closed()

    async def test_oversized_line_closes_instead_of_growing_memory(self):
        reader=asyncio.StreamReader(limit=16384)
        writer=SimpleNamespace(close=lambda:None)
        client=GPSDInput(reader,writer)
        reader.feed_data(b'x'*20000+b'\n');await client.task
        self.assertTrue(client.failed);self.assertFalse(client.pending)

    async def test_active_gpsd_uses_daemon_without_opening_uart(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        store=Store(tmp.name);self.addCleanup(store.db.close)
        ui=SimpleNamespace(running=True,screen='map',store=store,launch_state='',startup_release=None)
        backend=SimpleNamespace(engine=SimpleNamespace(is_running=True),update_location_policy=lambda:None)
        ui.backend=backend;gps=GPS(ui)
        source=SimpleNamespace(gpsd=True,read=lambda:[],close=lambda:None)
        async def finish(_):ui.running=False
        with patch('meshcore_zero.gpsd.GPSDInput.connect',AsyncMock(return_value=source)) as connect,patch('meshcore_zero.gps.SerialInput') as serial,patch('meshcore_zero.gps.port_available',AsyncMock()) as available,patch('meshcore_zero.gps.asyncio.sleep',finish):
            await gps.run()
            connect.assert_awaited_once();serial.assert_not_called();available.assert_not_awaited()
        self.assertIsNone(gps.serial)

    async def test_unavailable_gpsd_falls_back_only_when_uart_is_safe(self):
        for safe in (True,False):
            with tempfile.TemporaryDirectory() as tmp:
                store=Store(tmp)
                ui=SimpleNamespace(running=True,screen='map',store=store,launch_state='',startup_release=None)
                ui.backend=SimpleNamespace(engine=SimpleNamespace(is_running=True),update_location_policy=lambda:None)
                gps=GPS(ui);source=SimpleNamespace(read=lambda:[],close=lambda:None)
                async def finish(_):ui.running=False
                with patch('meshcore_zero.gpsd.GPSDInput.connect',AsyncMock(side_effect=ConnectionRefusedError)),patch('meshcore_zero.gps.port_available',AsyncMock(return_value=safe)),patch('meshcore_zero.gps.SerialInput',return_value=source) as serial,patch('meshcore_zero.gps.asyncio.sleep',finish):
                    await gps.run();self.assertEqual(serial.called,safe)
                    if not safe:self.assertEqual(gps.status,'GPS service unavailable')
                store.db.close()

    async def test_browser_gps_lease_works_outside_native_map_and_expires_without_broadcast(self):
        for until,expected in ((40,1),(9,0)):
            with tempfile.TemporaryDirectory() as tmp:
                store=Store(tmp);store.set('gps_broadcast','off')
                ui=SimpleNamespace(running=True,screen='inbox',store=store,launch_state='',startup_release=None,
                    web=SimpleNamespace(server=SimpleNamespace(gps_until=until)))
                ui.backend=SimpleNamespace(engine=SimpleNamespace(is_running=True),update_location_policy=lambda:None,announce=AsyncMock())
                gps=GPS(ui);source=SimpleNamespace(gpsd=True,read=lambda:[],close=lambda:None)
                async def finish(_):ui.running=False
                with patch('meshcore_zero.gps.time.monotonic',return_value=10),patch('meshcore_zero.gpsd.GPSDInput.connect',AsyncMock(return_value=source)) as connect,patch('meshcore_zero.gps.asyncio.sleep',finish):
                    await gps.run();self.assertEqual(connect.await_count,expected)
                ui.backend.announce.assert_not_awaited();self.assertEqual(store.get('gps_broadcast'),'off')
                store.db.close()
