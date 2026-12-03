# Every transition below is read from contracts/Indemnity.sol + scripts/deploy.js in
# github.com/pgalyen1987/INDN (shallow clone, 2026-12-03). Nothing invented.
W, H = 720, 445   # 1.618
ink1, ink2, ink3 = "#eef1f7", "#a8b1c2", "#7b8498"
line, green, teal = "rgba(148,163,184,0.22)", "#8fe05a", "#2dd4bf"
dead = "#5a6274"
mono = "'JetBrains Mono','Menlo','DejaVu Sans Mono',monospace"
disp = "'Space Grotesk','Segoe UI',system-ui,sans-serif"
s = []
A = s.append
A(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="int ind">')
A('<title id="int">Indemnity: the escrow state machine, and the one exit that was never wired</title>')
A('<desc id="ind">A transfer is held in escrow for seven days, then anyone may call claim and the receiver is '
  'paid less a 0.25% protocol fee. The payer can open a dispute inside that window by paying the Kleros '
  'arbitration fee. The jury step was never activated because no Kleros court whitelisted the contract, so the '
  'only exit from a dispute is the 180-day reclaim. An allowlisted exchange address bypasses escrow entirely.</desc>')
A(f'<rect width="{W}" height="{H}" fill="#0b0f18"/>')
A('<defs>'
  f'<marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="{ink2}"/></marker>'
  f'<marker id="ag" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="{green}"/></marker>'
  f'<marker id="ad" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="{dead}"/></marker>'
  '</defs>')

def box(x, y, w, h, label, sub, col=ink1, border=line, dash=None, fill="rgba(255,255,255,0.03)"):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    A(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{border}" stroke-width="1.25"{d}/>')
    A(f'<text x="{x+w/2}" y="{y+23}" text-anchor="middle" font-family={mono!r} font-size="13.5" fill="{col}">{label}</text>')
    A(f'<text x="{x+w/2}" y="{y+41}" text-anchor="middle" font-family={disp!r} font-size="11" fill="{ink3}">{sub}</text>')

# headings
A(f'<text x="24" y="26" font-family={disp!r} font-size="15" font-weight="700" fill="{ink1}">Every ordinary transfer waits 7 days. One exit was never wired.</text>')
A(f'<text x="24" y="44" font-family={disp!r} font-size="11.5" fill="{ink2}">Escrow states and transitions, read from <tspan font-family={mono!r}>Indemnity.sol</tspan></text>')

# bypass lane
by = 78
A(f'<line x1="24" y1="{by}" x2="690" y2="{by}" stroke="{teal}" stroke-width="1.25" stroke-dasharray="5 4" marker-end="url(#ah)" opacity="0.85"/>')
A(f'<text x="28" y="{by-8}" font-family={disp!r} font-size="11" fill="{teal}">an allowlisted exchange address: settles instantly, no escrow, no fee</text>')

# lane 1 — the path that works
L1 = 108
box(24, L1, 132, 56, 'transfer()', 'payer sends')
box(190, L1, 174, 56, 'Escrowed', 'unlockTime = +7 days', col=ink1, border="rgba(45,212,191,0.45)")
box(452, L1, 238, 56, 'Released', 'receiver paid, less 0.25%', col=ink1, border="rgba(143,224,90,0.45)")
A(f'<line x1="156" y1="{L1+28}" x2="188" y2="{L1+28}" stroke="{ink2}" stroke-width="1.25" marker-end="url(#ah)"/>')
A(f'<line x1="364" y1="{L1+28}" x2="450" y2="{L1+28}" stroke="{green}" stroke-width="1.5" marker-end="url(#ag)"/>')
A(f'<text x="407" y="{L1+20}" text-anchor="middle" font-family={mono!r} font-size="10.5" fill="{green}">claim()</text>')

# the dispute drop
L2 = 232
A(f'<line x1="277" y1="{L1+56}" x2="277" y2="{L2-2}" stroke="{ink2}" stroke-width="1.25" marker-end="url(#ah)"/>')
A(f'<text x="289" y="{L1+78}" font-family={mono!r} font-size="10.5" fill="{ink2}">dispute()</text>')
A(f'<text x="289" y="{L1+93}" font-family={disp!r} font-size="10" fill="{ink3}">payer, inside the window,</text>')
A(f'<text x="289" y="{L1+106}" font-family={disp!r} font-size="10" fill="{ink3}">paying the arbitration fee in ETH</text>')

# lane 2 — the path that is dead
box(190, L2, 150, 56, 'Disputed', 'funds stay held')
box(380, L2, 140, 56, 'Kleros jury', 'never activated', col=dead, border=dead, dash="5 4", fill="rgba(255,255,255,0.015)")
box(560, L2, 130, 56, 'ruling', 'release or refund', col=dead, border=dead, dash="5 4", fill="rgba(255,255,255,0.015)")
A(f'<line x1="340" y1="{L2+28}" x2="378" y2="{L2+28}" stroke="{dead}" stroke-width="1.25" stroke-dasharray="4 4" marker-end="url(#ad)"/>')
A(f'<line x1="520" y1="{L2+28}" x2="558" y2="{L2+28}" stroke="{dead}" stroke-width="1.25" stroke-dasharray="4 4" marker-end="url(#ad)"/>')
A(f'<text x="380" y="{L2+78}" font-family={disp!r} font-size="10.5" fill="{dead}">no Kleros court whitelisted the contract, so no jury can be asked</text>')

# the escape hatch: the solid road around the dead bridge
arc_y = L2 + 118
A(f'<path d="M265 {L2+56} L265 {arc_y} L620 {arc_y}" fill="none" stroke="{green}" stroke-width="1.5"/>')
box(545, arc_y+26, 160, 52, 'Refunded', 'payer reclaims', col=ink1, border="rgba(143,224,90,0.45)")
A(f'<line x1="620" y1="{arc_y}" x2="620" y2="{arc_y+24}" stroke="{green}" stroke-width="1.5" marker-end="url(#ag)"/>')
A(f'<text x="276" y="{arc_y-8}" font-family={mono!r} font-size="10.5" fill="{green}">reclaimStuckDispute()</text>')
A(f'<text x="276" y="{arc_y+16}" font-family={disp!r} font-size="10" fill="{ink3}">the only way out of a dispute: 180 days with no ruling</text>')
A('</svg>')
open('/home/me/RebelStudiosSoftware/images/indemnity/escrow-state-machine.svg','w').write("\n".join(s))
print("written, arc_y=", arc_y, "bottom box ends", arc_y+26+52, "of", H)
