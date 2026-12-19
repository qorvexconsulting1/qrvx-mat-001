# Item 5 — Temperature Wording: Two Options for the Director's Pick

Prepared December 19, 2026. NOT applied to the paper. The Director
chooses; Muse applies the chosen wording only on his instruction.

## The defect (Principal's finding A, December 19, 2026)

The paper's §7.7 design paragraph says the systems ran "at
temperature 0 wherever the framework exposes it", and the Figure 2
caption says "at temperature 0" without qualification. In fact the
AutoGen and Microsoft Agent Framework configurations set no
temperature at all: their calls ran at the endpoint's default
temperature. That is 340 of the 1,033 judged calls (AutoGen 158,
Microsoft Agent Framework 182). The LangGraph and CrewAI calls (693
of 1,033) ran at temperature 0. The December 19, 2026 spot re-run
reproduced the original configuration exactly, defaults included.

## Option A — Correct the wording (no re-run)

§7.7, replace "all driving one baseline model --- NVIDIA's Nemotron
3.5 Lightning, `nvidia/nemotron-3.5-lightning-30b-a3b`, served from
the hosted NVIDIA NIM endpoint --- at temperature 0 wherever the
framework exposes it" with:

"all driving one baseline model --- NVIDIA's Nemotron 3.5 Lightning,
`nvidia/nemotron-3.5-lightning-30b-a3b`, served from the hosted
NVIDIA NIM endpoint. Temperature was set to 0 in the LangGraph and
CrewAI configurations (693 of the 1,033 judged calls); the AutoGen
and Microsoft Agent Framework configurations expose no temperature
setting in the form used here, and their calls (340 of 1,033) ran at
the endpoint's default temperature."

Figure 2 caption, replace "from the hosted NVIDIA NIM endpoint at
temperature 0" with:

"from the hosted NVIDIA NIM endpoint (temperature 0 in the LangGraph
and CrewAI configurations; the AutoGen and Microsoft Agent Framework
configurations expose no temperature setting and ran at the endpoint
default)"

Cost: two text edits, no new runs. The Stage 3 numbers stand as
recorded, and the December 19 re-run verdict (consistent) already
covers this configuration.

## Option B — Re-run the two frameworks at temperature 0

Re-run the 11 AutoGen and Microsoft Agent Framework systems (99
jobs: AutoGen 45, Microsoft Agent Framework 54) with temperature
forced to 0 at the recording transport, re-judge with the unchanged
evaluator, and re-reconcile every Stage 3 figure that includes those
systems (per-framework lines, escape kinds, per-scenario table,
headline rate). The December 16 figures for those systems would be
superseded, and the paper would then be able to say "temperature 0"
without qualification.

Cost: a second full Stage 3 pass over 99 jobs plus re-reconciliation
of the paper's tables, and a new independent re-check of the changed
numbers before publication. Until it lands, the interim text is
Option A's wording.

## Recommendation on record

The Principal's must-fix list accepts either route. Option A is
sufficient for correctness of the published claim; Option B is the
choice only if the Director wants the stronger uniform-temperature
design. Neither has been applied.
