"""Author native masks from the web toolbar paths (requires resvg-py only here)."""
from pathlib import Path
import re
import resvg_py

root = Path(__file__).resolve().parents[1]
source = (root/'meshcore_zero/web_static/start.js').read_text()
dest = root/'assets/icons'
dest.mkdir(exist_ok=True)
for name in ('chat', 'add', 'nodes', 'map', 'settings'):
    path = re.search(r"\b"+name+r":\s*'([^']+)'", source)[1]
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{path}" fill="none" stroke="white" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    (dest/f'{name}.png').write_bytes(resvg_py.svg_to_bytes(svg_string=svg, width=96, height=96))
