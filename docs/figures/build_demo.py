"""Render the animated README demo from real output.  Run from the repo root:
python docs/figures/build_demo.py"""
import html, pathlib, subprocess, sys

CMD = ["merge", "examples/agent-role-policy.json"]
out = subprocess.run([sys.executable, "-m", "qrvx", *CMD], capture_output=True, text=True).stdout
policy = [
    ("dim", "# two statements for one agent"),
    ("ink", "Allow  s3:GetObject                    customer-records/*"),
    ("ink", "Allow  s3:PutObject, s3:DeleteObject   agent-scratch/*"),
    ("ink", ""),
]
rows = [(k, t, 0.0) for k, t in policy] + [("cmd", "$ qrvx " + " ".join(CMD), 0.8)]
t = 2.2
for line in out.rstrip().split("\n"):
    kind = "bad" if line.startswith("ESCALATES") or "Delete" in line else "ink"
    rows.append((kind, line, t))
    t += 0.35
W, LH, TOP = 900, 27, 78
H = TOP + LH * len(rows) + 14
body = "".join(
    f'<text class="{k}" x="28" y="{TOP + i * LH}" style="animation-delay:{d:.2f}s" '
    f'xml:space="preserve">{html.escape(s)}</text>\n' for i, (k, s, d) in enumerate(rows))
pathlib.Path("docs/figures/demo.svg").write_text(f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="qrvx merge finds three permissions nobody granted">
<style>
text{{font:16px ui-monospace,SFMono-Regular,Menlo,Consolas,"DejaVu Sans Mono",monospace;animation:show .25s both}}
.ink{{fill:#dbe4ee}}.dim{{fill:#8b9bb0}}.cmd{{fill:#e0b93a}}.bad{{fill:#ff8f85;font-weight:700}}
@keyframes show{{from{{opacity:0}}to{{opacity:1}}}}
@media (prefers-reduced-motion:reduce){{text{{animation:none}}}}
</style>
<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="12" fill="#0d1117" stroke="#3a4a60"/>
<circle cx="26" cy="24" r="6" fill="#ff5f57"/><circle cx="46" cy="24" r="6" fill="#febc2e"/><circle cx="66" cy="24" r="6" fill="#28c840"/>
{body}</svg>
''')
