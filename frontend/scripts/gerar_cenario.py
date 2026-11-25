"""Gera public/cenario/obra.svg: canteiro de obra ao entardecer (ilustração própria, MIT).

    python frontend/scripts/gerar_cenario.py

Seed fixa: o resultado é sempre o mesmo.
"""

from __future__ import annotations

import random
from pathlib import Path

W, H = 1920, 1080
CHAO = 900
rng = random.Random(7)
out: list[str] = []
add = out.append

add(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid slice">')
add("""<defs>
  <linearGradient id="ceu" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#070b10"/><stop offset=".45" stop-color="#111a23"/>
    <stop offset=".72" stop-color="#2a2a2e"/><stop offset=".82" stop-color="#7a4426"/>
    <stop offset=".86" stop-color="#c86a2c"/><stop offset="1" stop-color="#1a1410"/>
  </linearGradient>
  <radialGradient id="sol" cx=".35" cy=".84" r=".45">
    <stop offset="0" stop-color="#ff9a3c" stop-opacity=".55"/><stop offset="1" stop-color="#ff9a3c" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="luz"><stop offset="0" stop-color="#ffc46b" stop-opacity=".9"/>
    <stop offset=".25" stop-color="#ffa53a" stop-opacity=".35"/><stop offset="1" stop-color="#ff8a1f" stop-opacity="0"/></radialGradient>
  <radialGradient id="vinheta" cx=".5" cy=".45" r=".75">
    <stop offset=".55" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".75"/>
  </radialGradient>
  <linearGradient id="chao" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#15130f"/><stop offset="1" stop-color="#07090b"/></linearGradient>
</defs>""")
add(f'<rect width="{W}" height="{H}" fill="url(#ceu)"/>')
add(f'<rect width="{W}" height="{H}" fill="url(#sol)"/>')

# estrelas
for _ in range(90):
    x, y = rng.uniform(0, W), rng.uniform(0, H * 0.4)
    add(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{rng.uniform(.5, 1.4):.1f}" fill="#dfe8f0" opacity="{rng.uniform(.15, .6):.2f}"/>')


def predio(x: float, w: float, h: float, cor: str, dens: float, luz_op: tuple[float, float]) -> None:
    topo = CHAO - h
    add(f'<rect x="{x:.0f}" y="{topo:.0f}" width="{w:.0f}" height="{h:.0f}" fill="{cor}"/>')
    for jy in range(int(topo) + 10, CHAO - 8, 14):
        for jx in range(int(x) + 6, int(x + w) - 6, 10):
            if rng.random() < dens:
                add(f'<rect x="{jx}" y="{jy}" width="4" height="6" fill="#ffb457" '
                    f'opacity="{rng.uniform(*luz_op):.2f}"/>')


# skyline distante e média
x = -20
while x < W:
    w = rng.uniform(40, 110)
    predio(x, w, rng.uniform(90, 300), "#0f151b", 0.10, (0.25, 0.7))
    x += w + rng.uniform(-10, 8)
x = -40
while x < W:
    w = rng.uniform(70, 160)
    if not 1080 < x < 1560:
        predio(x, w, rng.uniform(60, 200), "#0b1015", 0.16, (0.45, 0.95))
    x += w + rng.uniform(30, 120)

# prédio em construção: estrutura de concreto com andares
bx, bw, andares, alt_andar = 1120, 380, 13, 34
base = CHAO
add('<g stroke="#3b4652" stroke-width="5">')
for i in range(andares + 1):
    y = base - i * alt_andar
    add(f'<line x1="{bx}" y1="{y}" x2="{bx + bw}" y2="{y}"/>')
for c in range(0, bw + 1, 76):
    topo = base - andares * alt_andar - (0 if c < bw - 80 else -alt_andar * 2)
    add(f'<line x1="{bx + c}" y1="{base}" x2="{bx + c}" y2="{topo}"/>')
add("</g>")
for i in range(1, andares - 2):
    for c in range(0, bw - 76, 76):
        if rng.random() < 0.35:
            y = base - i * alt_andar + 4
            add(f'<rect x="{bx + c + 4}" y="{y}" width="68" height="{alt_andar - 8}" fill="#ffae4a" '
                f'opacity="{rng.uniform(.18, .5):.2f}"/>')
# andaime / tela na fachada
add('<g stroke="#f2b705" stroke-width="1" opacity=".35">')
for i in range(0, 8 * alt_andar, 12):
    add(f'<line x1="{bx - 18}" y1="{base - i}" x2="{bx}" y2="{base - i}"/>')
add(f'<line x1="{bx - 18}" y1="{base}" x2="{bx - 18}" y2="{base - 8 * alt_andar}"/></g>')

# grua
mx, my_topo = 1640, 250
add('<g stroke="#2c3742" stroke-width="3" fill="none">')
add(f'<rect x="{mx}" y="{my_topo}" width="26" height="{CHAO - my_topo}"/>')
for y in range(my_topo, CHAO, 26):
    add(f'<line x1="{mx}" y1="{y}" x2="{mx + 26}" y2="{y + 26}"/><line x1="{mx + 26}" y1="{y}" x2="{mx}" y2="{y + 26}"/>')
add(f'<line x1="{mx - 520}" y1="{my_topo}" x2="{mx + 200}" y2="{my_topo}" stroke-width="7"/>')
add(f'<line x1="{mx - 520}" y1="{my_topo + 18}" x2="{mx + 26}" y2="{my_topo + 18}"/>')
for x in range(mx - 520, mx + 26, 30):
    add(f'<line x1="{x}" y1="{my_topo}" x2="{x + 15}" y2="{my_topo + 18}"/><line x1="{x + 15}" y1="{my_topo + 18}" x2="{x + 30}" y2="{my_topo}"/>')
add(f'<line x1="{mx + 13}" y1="{my_topo - 70}" x2="{mx - 400}" y2="{my_topo}"/><line x1="{mx + 13}" y1="{my_topo - 70}" x2="{mx + 190}" y2="{my_topo}"/>')
add(f'<line x1="{mx + 13}" y1="{my_topo - 70}" x2="{mx + 13}" y2="{my_topo}"/>')
add(f'<line x1="{mx - 330}" y1="{my_topo + 18}" x2="{mx - 330}" y2="{my_topo + 260}" stroke-width="1.5"/>')
add("</g>")
add(f'<rect x="{mx + 140}" y="{my_topo + 4}" width="60" height="34" fill="#2c3742"/>')
add(f'<rect x="{mx - 345}" y="{my_topo + 260}" width="30" height="20" fill="#f2b705" opacity=".8"/>')
add(f'<circle cx="{mx + 13}" cy="{my_topo - 72}" r="4" fill="#ff3b30"/>')
add(f'<circle cx="{mx + 13}" cy="{my_topo - 72}" r="22" fill="#ff3b30" opacity=".18"/>')

# lança articulada trabalhando na fachada
lx = 960
add('<g stroke-linecap="round">')
add(f'<rect x="{lx - 50}" y="{CHAO - 34}" width="120" height="22" rx="4" fill="#f2b705"/>')
add(f'<rect x="{lx - 18}" y="{CHAO - 58}" width="46" height="26" rx="4" fill="#232d36"/>')
add(f'<line x1="{lx + 5}" y1="{CHAO - 50}" x2="{lx + 70}" y2="{CHAO - 210}" stroke="#232d36" stroke-width="13"/>')
add(f'<line x1="{lx + 70}" y1="{CHAO - 210}" x2="{lx + 40}" y2="{CHAO - 300}" stroke="#232d36" stroke-width="10"/>')
add(f'<line x1="{lx + 40}" y1="{CHAO - 300}" x2="{bx - 40}" y2="{CHAO - 330}" stroke="#f2b705" stroke-width="8"/>')
add("</g>")
add(f'<rect x="{bx - 52}" y="{CHAO - 352}" width="44" height="22" fill="#f2b705"/>')
add(f'<path d="M{bx - 52} {CHAO - 352} v-16 h44 v16" stroke="#232d36" stroke-width="3" fill="none"/>')
add(f'<circle cx="{bx - 30}" cy="{CHAO - 360}" r="70" fill="url(#luz)"/>')
add(f'<circle cx="{lx - 30}" cy="{CHAO - 10}" r="12" fill="#11161b"/><circle cx="{lx + 50}" cy="{CHAO - 10}" r="12" fill="#11161b"/>')

# chão e luzes de obra
add(f'<rect x="0" y="{CHAO}" width="{W}" height="{H - CHAO}" fill="url(#chao)"/>')
for px in (340, 720, 1320, 1840):
    add(f'<line x1="{px}" y1="{CHAO}" x2="{px}" y2="{CHAO - 110}" stroke="#262f37" stroke-width="4"/>')
    add(f'<circle cx="{px}" cy="{CHAO - 112}" r="5" fill="#ffd28a"/>')
    add(f'<circle cx="{px}" cy="{CHAO - 112}" r="110" fill="url(#luz)" opacity=".55"/>')
for _ in range(70):
    x, y = rng.uniform(0, W), rng.uniform(CHAO + 8, H)
    add(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{rng.uniform(.8, 2.2):.1f}" fill="#ffb457" opacity="{rng.uniform(.2, .7):.2f}"/>')

add(f'<rect width="{W}" height="{H}" fill="url(#vinheta)"/>')
add("</svg>")

destino = Path(__file__).resolve().parent.parent / "public" / "cenario" / "obra.svg"
destino.parent.mkdir(parents=True, exist_ok=True)
destino.write_text("\n".join(out), encoding="utf-8")
print(f"{destino} ({destino.stat().st_size // 1024} KB)")
