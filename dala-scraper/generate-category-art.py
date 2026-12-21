"""Regenerate the editable vector artwork used by modern category tiles."""
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent / "static-fancy" / "images"

# Flat studio objects keep the tiles distinct without inventing product packaging.
ART = {
    "paint": ("Paint & Mediums", "#e8cfc1", "#d8634e", '<circle cx="244" cy="151" r="75" fill="#fff9ed"/><circle cx="244" cy="151" r="55" fill="#d8634e"/><circle cx="244" cy="151" r="22" fill="#fff9ed"/><path d="M74 220l135-164 18 14L92 234z" fill="#354c4b"/><path d="M209 56l23-30 17 15-22 29z" fill="#e8af59"/>'),
    "clay-dough": ("Clay & Dough", "#d9d1c3", "#8b6c9d", '<ellipse cx="204" cy="227" rx="120" ry="31" fill="#c0b4a4"/><path d="M119 87c10 88 25 139 85 139s75-51 85-139z" fill="#8b6c9d"/><ellipse cx="204" cy="87" rx="85" ry="25" fill="#af91bb"/><ellipse cx="204" cy="87" rx="51" ry="11" fill="#d9d1c3"/><circle cx="310" cy="205" r="30" fill="#e1a875"/>'),
    "drawing": ("Drawing", "#d4dce1", "#546c9d", '<g transform="rotate(-22 200 160)"><rect x="116" y="49" width="35" height="200" fill="#e5b85e"/><path d="M116 49h35l-17-37z" fill="#f6e7c4"/><path d="M128 25l6-13 6 13z" fill="#273c4c"/><rect x="116" y="226" width="35" height="23" fill="#db7662"/><rect x="184" y="67" width="35" height="200" fill="#546c9d"/><path d="M184 67h35l-17-37z" fill="#f6e7c4"/><rect x="252" y="43" width="35" height="200" fill="#4a9996"/><path d="M252 43h35l-17-37z" fill="#f6e7c4"/></g>'),
    "craft": ("Craft Materials", "#e2d6da", "#ac697e", '<circle cx="157" cy="121" r="59" fill="#ac697e"/><circle cx="157" cy="121" r="17" fill="#e2d6da"/><circle cx="280" cy="173" r="68" fill="#dfad5d"/><circle cx="280" cy="173" r="18" fill="#e2d6da"/><path d="M65 212c42-28 72-22 96 3 31 33 63 27 93-5" fill="none" stroke="#44695e" stroke-width="12" stroke-linecap="round"/>'),
    "decoupage": ("Decoupage & Adhesives", "#dcdccf", "#789486", '<rect x="92" y="67" width="147" height="161" transform="rotate(-15 92 67)" fill="#789486"/><rect x="148" y="60" width="143" height="173" transform="rotate(12 148 60)" fill="#f8f4e8"/><path d="M185 107l50 50-50 50-50-50z" fill="#d58b6c"/><circle cx="284" cy="203" r="29" fill="#e0b85f"/>'),
    "brushes": ("Brushes", "#d5dfd7", "#527b74", '<g transform="rotate(19 200 155)"><path d="M102 47h30l-4 90h-22z" fill="#d3b37d"/><path d="M103 20c-3 24 4 30 14 30s17-6 14-30l-14-18z" fill="#d66553"/><rect x="106" y="137" width="22" height="151" rx="9" fill="#527b74"/><path d="M191 44h30l-4 93h-22z" fill="#d3b37d"/><path d="M193 19c-1 21 4 28 13 28s14-7 13-28L206 1z" fill="#e4ac50"/><rect x="195" y="137" width="22" height="151" rx="9" fill="#334b53"/><path d="M279 47h30l-4 90h-22z" fill="#d3b37d"/><path d="M280 20c-3 24 4 30 14 30s17-6 14-30L294 2z" fill="#7698aa"/><rect x="283" y="137" width="22" height="151" rx="9" fill="#527b74"/></g>'),
    "canvas-paper": ("Canvas & Paper", "#dedbd1", "#c08b67", '<rect x="91" y="53" width="215" height="184" fill="#a67d5d"/><rect x="105" y="67" width="187" height="156" fill="#f8f5ec"/><path d="M132 170c39-54 57-57 85-18 20 28 39 28 61-16" fill="none" stroke="#c08b67" stroke-width="24" stroke-linecap="round"/><circle cx="237" cy="107" r="23" fill="#e4bd5d"/><path d="M76 243h244" stroke="#6f665e" stroke-width="8" stroke-linecap="round"/>'),
    "dyes": ("Dyes", "#d2ddd9", "#3e8c90", '<path d="M192 41c-19 61-87 101-87 155a87 87 0 0 0 174 0c0-54-68-94-87-155z" fill="#3e8c90"/><path d="M138 185c8 39 29 52 55 52" fill="none" stroke="#a9d5d0" stroke-width="17" stroke-linecap="round"/><circle cx="306" cy="133" r="24" fill="#e4b55a"/><circle cx="82" cy="133" r="16" fill="#cc755e"/>'),
    "kids": ("Kids & Kits", "#e2d9c5", "#d7775c", '<rect x="89" y="70" width="112" height="112" rx="9" fill="#d7775c"/><rect x="206" y="111" width="112" height="112" rx="9" fill="#5b9293"/><circle cx="145" cy="126" r="24" fill="#f4e7cb"/><path d="M236 141h52v52h-52z" fill="#f4e7cb"/><circle cx="109" cy="218" r="21" fill="#d6ac5e"/>'),
    "stationery": ("Stationery", "#d7dce1", "#667795", '<rect x="89" y="48" width="206" height="211" rx="8" fill="#667795"/><rect x="107" y="48" width="188" height="211" rx="5" fill="#fcf9ed"/><path d="M135 96h119M135 128h119M135 160h99M135 192h119" stroke="#b5c1c7" stroke-width="5"/><path d="M291 34l25 8-56 183-25-8z" fill="#e0af59"/><path d="M235 217l25 8-25 35z" fill="#d9c19c"/>'),
    "tools": ("Tools & Accessories", "#ded9ce", "#6e817f", '<path d="M112 67h51v165h-51z" fill="#6e817f"/><path d="M127 89h21M127 112h13M127 135h21M127 158h13M127 181h21" stroke="#f5f1e6" stroke-width="4"/><g transform="rotate(27 252 150)"><rect x="238" y="97" width="28" height="155" rx="8" fill="#d2a365"/><path d="M238 97h28l-7-80h-14z" fill="#a7afb1"/><path d="M245 17h14l-7-31z" fill="#4a5556"/></g><circle cx="285" cy="217" r="29" fill="#ca785d"/>'),
    "other": ("Other Products", "#dcded9", "#68817b", '<rect x="83" y="96" width="104" height="126" rx="8" fill="#68817b"/><rect x="165" y="60" width="125" height="159" rx="8" fill="#e4b65e"/><circle cx="268" cy="194" r="52" fill="#c87963"/><circle cx="268" cy="194" r="18" fill="#f8f4e9"/>'),
}

for slug, (label, background, accent, artwork) in ART.items():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="400" height="320" viewBox="0 0 400 320">
  <rect width="400" height="320" fill="{background}"/>
  <path d="M0 258h400v62H0z" fill="#fffaf0" opacity=".34"/>
  {artwork}
  <text x="24" y="286" fill="#26302f" font-family="Arial, sans-serif" font-size="16" font-weight="700" letter-spacing="1.2">{escape(label.upper())}</text>
  <path d="M24 34h47" stroke="{accent}" stroke-width="5" stroke-linecap="round"/>
</svg>
'''
    (OUT / f"category-{slug}.svg").write_text(svg, encoding="utf-8")
