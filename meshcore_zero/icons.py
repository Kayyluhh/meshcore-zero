"""Cached native toolbar icons, sharing the browser toolbar's SVG artwork."""
from functools import lru_cache
from pathlib import Path
from PIL import Image

ASSETS = Path(__file__).resolve().parents[1]/'assets/icons'

@lru_cache(maxsize=32)
def tab_icon(name, size, color):
    with Image.open(ASSETS/f'{name}.png') as source:
        mask = source.getchannel('A').resize((size,size), Image.Resampling.LANCZOS)
    icon = Image.new('RGBA',(size,size),color)
    icon.putalpha(mask)
    return icon
