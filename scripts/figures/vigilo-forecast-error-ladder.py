import math
# Every number here is READ from ~/SAAS/Vigilo/RESULTS.md. Nothing invented.
CEIL_MAX, CEIL_P95 = 1.97, 1.93
PEAKS = [5.3, 65, 1444]
W, H = 720, 445                 # 720/445 = 1.618
PAD_L, PAD_R, PAD_T, PAD_B = 112, 150, 62, 74
x0, x1 = PAD_L, W - PAD_R
y0, y1 = H - PAD_B, PAD_T       # y0 = bottom (value 1), y1 = top
VMIN, VMAX = 1.0, 2000.0

def y(v):
    f = (math.log10(v) - math.log10(VMIN)) / (math.log10(VMAX) - math.log10(VMIN))
    return y0 - f * (y0 - y1)

ink1, ink2, ink3 = "#eef1f7", "#a8b1c2", "#7b8498"
line, green, teal = "rgba(148,163,184,0.22)", "#8fe05a", "#2dd4bf"
mono = "'JetBrains Mono','Menlo','DejaVu Sans Mono',monospace"
disp = "'Space Grotesk','Segoe UI',system-ui,sans-serif"

s = []
s.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="vgt vgd">')
s.append('<title id="vgt">Vigilo: measured forecast-error peaks against the benign ceiling</title>')
s.append('<desc id="vgd">A logarithmic scale of behavioural forecast error. Benign devices top out at 1.97. '
         'Three measured loud-attack peaks sit at 5.3, 65 and 1444 — up to 733 times the benign ceiling. '
         'The five missed infections sit inside the benign band.</desc>')
s.append(f'<rect width="{W}" height="{H}" fill="#0b0f18"/>')
# gridlines at each decade
for v in (1, 10, 100, 1000):
    yy = y(v)
    s.append(f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="{line}" stroke-width="1"/>')
    s.append(f'<text x="{x0-12}" y="{yy+4:.1f}" text-anchor="end" font-family={mono!r} font-size="12" fill="{ink3}">{v}</text>')
# the benign band: 1 -> 1.97
yb, yc = y(VMIN), y(CEIL_MAX)
s.append(f'<rect x="{x0}" y="{yc:.1f}" width="{x1-x0}" height="{yb-yc:.1f}" fill="rgba(45,212,191,0.10)"/>')
s.append(f'<line x1="{x0}" y1="{yc:.1f}" x2="{x1}" y2="{yc:.1f}" stroke="{teal}" stroke-width="1.5"/>')
s.append(f'<text x="{x1+10}" y="{yc-6:.1f}" font-family={disp!r} font-size="12.5" font-weight="600" fill="{teal}">benign ceiling 1.97</text>')
s.append(f'<text x="{x1+10}" y="{yc+11:.1f}" font-family={mono!r} font-size="11" fill="{ink3}">29 devices, p95 1.93</text>')
# the three measured peaks
cols = [x0 + (x1-x0)*f for f in (0.20, 0.50, 0.80)]
for cx, v in zip(cols, PEAKS):
    yy = y(v)
    s.append(f'<line x1="{cx:.1f}" y1="{yb:.1f}" x2="{cx:.1f}" y2="{yy:.1f}" stroke="{green}" stroke-width="2.5" stroke-linecap="round" opacity="0.5"/>')
    s.append(f'<circle cx="{cx:.1f}" cy="{yy:.1f}" r="5.5" fill="{green}"/>')
    s.append(f'<text x="{cx:.1f}" y="{yy-29:.1f}" text-anchor="middle" font-family={mono!r} font-size="17" fill="{ink1}">{v:g}</text>')
    s.append(f'<text x="{cx:.1f}" y="{yy-11:.1f}" text-anchor="middle" font-family={disp!r} font-size="11.5" font-weight="600" fill="{green}">{v/CEIL_MAX:.0f}&#215; the ceiling</text>')
# headings
s.append(f'<text x="{PAD_L-100}" y="30" font-family={disp!r} font-size="15" font-weight="700" fill="{ink1}">Loud attacks leave the noise floor. Quiet ones do not.</text>')
s.append(f'<text x="{PAD_L-100}" y="48" font-family={disp!r} font-size="12" fill="{ink2}">Peak behavioural forecast error per device, IoT-23 &#183; log scale</text>')
# footer: the honest limit
fy = H - 34
s.append(f'<text x="{PAD_L-100}" y="{fy}" font-family={disp!r} font-size="12" fill="{ink2}">'
         f'<tspan fill="{green}" font-weight="600">15 of 20</tspan> infected devices crossed the line at a 1% false-positive rate.</text>')
s.append(f'<text x="{PAD_L-100}" y="{fy+16}" font-family={disp!r} font-size="12" fill="{ink3}">'
         f'The other 5 never left the band &#8212; one capture held 16 malicious flows among 3,193.</text>')
s.append('</svg>')
open('/home/me/RebelStudiosSoftware/images/vigilo/forecast-error-ladder.svg','w').write("\n".join(s))
print("ceiling y=%.1f  peaks:" % yc, [(v, round(y(v),1), round(v/CEIL_MAX)) for v in PEAKS])
