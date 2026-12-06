"""Public Bitcoin donation destination. No wallet, keys or payment processing."""
ADDRESS='bc1qfza9fgyrp7pe8kule4g690mhz7gavat8chqdu5'
# Uppercase Bech32 is equivalent and produces a less dense alphanumeric QR.
URI='bitcoin:'+ADDRESS.upper()


def valid_address(address):
    """Check BIP173 checksum and witness-v0/20-byte address shape."""
    alphabet='qpzry9x8gf2tvdw0s3jn54khce6mua7l'
    try:
        hrp,data=address.lower().rsplit('1',1)
        values=[alphabet.index(c) for c in data]
    except ValueError:return False
    if address!=address.lower() and address!=address.upper():return False
    if hrp!='bc' or len(values)!=39 or values[0]!=0:return False
    check=1
    for value in [ord(c)>>5 for c in hrp]+[0]+[ord(c)&31 for c in hrp]+values:
        top=check>>25;check=((check&0x1ffffff)<<5)^value
        for i,g in enumerate((0x3b6a57b2,0x26508e6d,0x1ea119fa,0x3d4233dd,0x2a1462b3)):
            if (top>>i)&1:check^=g
    return check==1


def draw(ui):
    from pathlib import Path
    from PIL import Image,ImageDraw
    from .ui import BG,TEXT,MUTED,ACCENT
    img=Image.new('RGB',(320,170),BG);ui.draw_tabs(img)
    qr=Image.open(Path(__file__).resolve().parent.parent/'assets/donation-qr.png').convert('RGB')
    img.paste(qr,(5,30))
    def text(x,y,s,color=TEXT,size=10,bold=False,width=190):ui.text.draw(img,(x,y),s,color,size,bold,width)
    text(127,27,'Support MeshCore',ACCENT,12,True)
    text(127,48,'Bitcoin · mainnet',MUTED,10)
    text(127,67,'Donation address',TEXT,10,True)
    for i in range(0,len(ADDRESS),14):text(127,84+(i//14)*13,ADDRESS[i:i+14],TEXT,10)
    text(127,132,'Any amount · thank you!',MUTED,9)
    text(8,157,'Scan QR with your wallet    Esc back',MUTED,8,width=304)
    return img
