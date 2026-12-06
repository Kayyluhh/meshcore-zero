#!/usr/bin/env python3
"""Generate exact, logo-free donation QR assets. Development tools only."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from meshcore_zero.donations import ADDRESS,URI,valid_address
import qrcode
import zxingcpp
from PIL import Image

assert valid_address(ADDRESS),'Invalid Bitcoin address'
qr=qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M,border=4,box_size=3)
qr.add_data(URI);qr.make(fit=True)
assert len(qr.get_matrix())*3<=124,'QR too large for native screen'
for target,scale in ((ROOT/'assets/donation-qr.png',3),(ROOT/'docs/images/donate-bitcoin.png',10)):
 qr.box_size=scale;target.parent.mkdir(exist_ok=True)
 qr.make_image(fill_color='black',back_color='white').convert('RGB').save(target)
 decoded=zxingcpp.read_barcode(Image.open(target))
 assert decoded and decoded.text==URI,(target,'QR round-trip failed')
 print(target.relative_to(ROOT),Image.open(target).size,'verified')
