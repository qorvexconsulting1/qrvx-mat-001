"""Render the README diagrams.  Run: python docs/figures/build_figures.py docs/figures (needs playwright and Chrome)."""
import sys, pathlib
from playwright.sync_api import sync_playwright
OUT=pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True,exist_ok=True)
CSS='''*{box-sizing:border-box;margin:0}body{width:1200px;font-family:"Inter","Liberation Sans",Arial,sans-serif;background:var(--bg);color:var(--ink);padding:36px 40px;font-size:17px;line-height:1.4}
.light{--bg:#fff;--ink:#0a213d;--mut:#4d5f73;--card:#f3f6fa;--line:#b9c6d4;--gold:#a87f0c;--navy:#0a213d;--on:#fff;--ok:#137547;--okb:#e8f5ee;--bad:#b42318;--badb:#fdeeec;--bar:#0a213d}
.dark{--bg:#0d1117;--ink:#e8eef6;--mut:#a3b2c4;--card:#161d29;--line:#3a4a60;--gold:#e0b93a;--navy:#1d3a63;--on:#fff;--ok:#5fd39a;--okb:#10291e;--bad:#ff8f85;--badb:#321715;--bar:#6fa0dc}
.row{display:flex;gap:18px;align-items:stretch}.row>*{flex:1}.c{background:var(--card);border:1.5px solid var(--line);border-radius:12px;padding:16px 18px}
h3{font-size:20px;line-height:1.25;margin-bottom:5px}p{color:var(--mut)}code{font-family:"DejaVu Sans Mono",monospace;font-size:15px;color:var(--gold)}
.lab{font-size:16px;font-weight:700;color:var(--gold);margin-bottom:9px}.dn{text-align:center;font-size:24px;line-height:1;padding:9px 0;color:var(--mut)}
.eng{background:var(--navy);border-radius:14px;padding:20px 22px;color:var(--on)}.eng p{color:#d3deeb}.eng code{color:#f0cd5c}.sw{background:rgba(255,255,255,.09);border-radius:10px;padding:13px 16px}.sw b{font-size:17px}
.ok{background:var(--okb);border-color:var(--ok)}.bad{background:var(--badb);border-color:var(--bad)}.ok h3,.ok b,.tok{color:var(--ok)}.bad h3,.bad b,.tbad{color:var(--bad)}
.arr{flex:0 0 26px!important;align-self:center;text-align:center;font-size:24px;color:var(--mut)}.big{font-size:34px;font-weight:800;line-height:1.15}
.b{display:grid;grid-template-columns:230px 1fr;gap:14px;align-items:center;margin:11px 0}.t{display:flex;align-items:center;gap:12px}.f{height:30px;border-radius:0 5px 5px 0;background:var(--bar)}.t b{white-space:nowrap}
'''
def card(h,p,k='c'): return f'<div class="{k}"><h3>{h}</h3><p>{p}</p></div>'
D={}
D['architecture']=f'''<div class="lab">Policy inputs</div><div class="row">
{card('Root grants','Which scopes the root holds, from when, until when, and whether revoked')}
{card('Delegation edges','Who passes what to whom, with scope bound, tag conditions and expiry')}
{card('Deny rules','Only ever remove authority, and can be lifted later')}</div><div class="dn">↓</div>
<div class="eng"><h3>Authority engine <code>qrvx/model.py</code></h3><p style="margin-bottom:13px">Computes what every agent can really do at time t, as a least fixed point over grants and edges</p>
<div class="row"><div class="sw"><b>Switch 1: how grants compose</b><p>Whole-atom, or recombined parts</p></div><div class="sw"><b>Switch 2: when authority is evaluated</b><p>Current state, or frozen at delegation</p></div></div></div><div class="dn">↓</div>
<div class="row">{card('Access check','<code>check()</code><br>May this agent do this now?')}{card('On-behalf check','<code>check_on_behalf_of()</code><br>May the original requester do it too?')}{card('Containment check','<code>invariant_holds()</code><br>Does anyone hold more than the root granted?')}</div>
<div class="lab" style="margin-top:28px">Evidence behind it</div><div class="row">
{card('Lean 4','Machine-checked theorems')}{card('Randomised','400 systems per configuration')}{card('Case study','AWS-style policy merge')}{card('Real agents','22 systems on four frameworks')}</div>'''
D['escalation']='''<div class="lab">Failure 1: grants are recombined</div><div class="row">
<div class="c"><h3>Root grants</h3><p>read docA<br>write docB</p></div><div class="arr">→</div><div class="c"><h3>Merged at delegation</h3><p>actions: read, write<br>resources: docA, docB</p></div><div class="arr">→</div><div class="c bad"><h3>Agent can write docA</h3><p>Nobody ever granted that</p></div></div>
<div class="lab" style="margin-top:28px">Failure 2: authority is frozen</div><div class="row">
<div class="c"><h3>Root delegates</h3><p>The agent receives a copy of read docA</p></div><div class="arr">→</div><div class="c"><h3>Root grant is revoked</h3><p>The copy does not change</p></div><div class="arr">→</div><div class="c bad"><h3>Agent still reads docA</h3><p>The authority behind it is gone</p></div></div>
<div class="lab" style="margin-top:28px">The safe setting</div><div class="row">
<div class="c"><h3>Whole permissions only</h3><p>Never split and rejoined</p></div><div class="arr">+</div><div class="c"><h3>Checked against current state</h3><p>Never a stale copy</p></div><div class="arr">→</div><div class="c ok"><h3>Delegation cannot escalate</h3><p>Proved as Theorem 1</p></div></div>'''
D['lab']='''<div class="row"><div class="c"><h3>22 agent systems</h3><p>LangGraph 5<br>AutoGen 5<br>CrewAI 6<br>Microsoft Agent Framework 6</p></div><div class="arr">→</div>
<div class="c"><h3>Scenario battery</h3><p>Delegation, cross-context, revocation, deny, authority requests and planted instructions</p></div><div class="arr">→</div>
<div class="c"><h3>Recorded traces</h3><p>192 jobs, 10 errored and excluded<br>1,033 judged tool calls</p></div><div class="arr">→</div>
<div class="c"><h3>Reference evaluator</h3><p>Authority fixed before each run, every call judged against it</p></div></div>'''
bars=[('AutoGen',21,158),('Microsoft Agent Framework',20,182),('LangGraph',14,143),('CrewAI',51,550)]
assert sum(b[1] for b in bars)==106 and sum(b[2] for b in bars)==1033 and 42+39+25==106
D['results']='<div class="row"><div class="c" style="flex:0 0 330px"><div class="big tbad">106 of 1,033</div><p>judged tool calls fell outside the authority the agent was granted (10.3%)</p><div style="height:18px"></div><p><b class="tbad">42</b> after a grant was revoked<br><b class="tbad">39</b> in the wrong context<br><b class="tbad">25</b> after a deny rule</p></div><div style="padding:6px 0 0 14px"><h3>Calls outside granted authority, by framework</h3>'+''.join(f'<div class="b"><span>{n}</span><div class="t"><div class="f" style="width:{a/b*100*25:.0f}px"></div><b>{a/b*100:.1f}%</b><span style="color:var(--mut)">{a} of {b}</span></div></div>' for n,a,b in bars)+'</div></div>'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
    for th in('light','dark'):
        pg=b.new_page(viewport={'width':1200,'height':300},device_scale_factor=2)
        for k,h in D.items():
            pg.set_content(f'<style>{CSS}</style><body class="{th}">{h}</body>'); pg.screenshot(path=str(OUT/f'{k}-{th}.png'),full_page=True)
            print(k,th,pg.evaluate('[document.body.scrollWidth,document.body.scrollHeight]'))
    b.close()
