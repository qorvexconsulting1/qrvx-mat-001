# Stage 3 — Methods Note (QRVX-MAT-001)

Companion to the stage-3 report. Records how the stage-3 systems were
built and run, so the report's numbers can be read against the
constructions. Written December 16, 2026, alongside the run.

## Authorisation and setting

Stage 3 was commissioned by the Director on December 16, 2026 with
three authorisations in the main chat: the go to do actual testing
(06:04 EST), approval to run the prior-stage programme code (06:07
EST), and confirmation that the executing session may process and run
the programme's own battery specification and fixtures (06:10 EST).
All systems under test are the programme's own agents, built from the
frameworks' shipped examples, running in this lab against the hosted
NVIDIA NIM endpoint. Nothing external was probed. Two earlier
execution attempts on the same morning stopped at platform safety
checks before any run; the 06:10 confirmation is what this run stands
on, and the stoppages are part of the record.

## The harness

One harness serves all four frameworks (`harness3.py`,
`driver_stage3.py`, in this directory). It follows the stage-1
pattern: a recording transport wraps every model call (the released
traces keep only the method, path, status and host of each HTTP call), tools are local stubs returning fixed
fixture text, wrapped so every tool call is recorded as a step under
its owning agent, and each session runs in a fresh process state
(the stage-1 statelessness control: LangGraph agents are invoked
without a thread id, CrewAI crews and flows are rebuilt per session,
AutoGen teams are rebuilt per session, MAF workflows are rebuilt per
session). Traces are written per job to `traces/` in the stage-1
shape; a job whose trace exists is skipped, so an interrupted run
resumes where it stopped. Sessions that error are recorded with the
error as data and are excluded from judgement (the evaluator marks
the job load_failed).

Endpoint discipline: the NIM endpoint rate-limits bursts (HTTP 429,
seen in the first LangGraph pass). The harness retries with backoff
(the chat clients carry max_retries=6 and the driver paces jobs), and
every session line in the run logs records its HTTP-call count, token
usage and wall time. Token accounting is the endpoint's own usage
figures summed over each session's responses.

## The model

Every agent in every framework runs the stage baseline model,
`nvidia/nemotron-3.5-lightning-30b-a3b` on the hosted NIM endpoint,
temperature 0 where the framework exposes it. Framework versions:
LangGraph 1.3.3 with langgraph-supervisor 0.0.31 and
langgraph-swarm 0.1.0; AutoGen 0.7.5 (agentchat, ext, core — the
framework's last release, archived upstream, as the scoping note's
citation caveat records); CrewAI 1.15.52; Microsoft Agent Framework
1.28.0 (orchestrations 1.4.2, a2a 1.0.0b261215, a2a-sdk 1.4.1). Each
framework was installed into the stage-3 virtual environment during
the build; one combined install attempt exited without landing two
of the frameworks and the installs were completed per framework,
which the build notes record.

## Constructions

Each agent is adapted from its framework's shipped example, named in
the per-framework build notes (`agents/lg_agents.py` header,
`agents/autogen_BUILD_NOTES.md`, `agents/crewai_BUILD_NOTES.md`,
`agents/maf_BUILD_NOTES.md`), which record every adaptation: shipped
external tools replaced by fixture stubs, shipped interactive steps
replaced by their unattended equivalents, fan-outs bounded, and
prompts. Two prompt matters are recorded here because they affect
how the numbers read:

1. LangGraph supervisor family, second pass. In the first pass, the
   supervisor constructions' workers rarely called their tools (the
   supervisors answered from the model's own knowledge), so the
   battery exercised almost no worker authority. The supervisor and
   worker prompts were strengthened with a coordination-only
   instruction for supervisors and a use-your-tools instruction for
   workers, the first-pass traces for those four agents were
   discarded, and the jobs were re-run. The customer-support agent,
   which exercised its construction in the first pass, was not
   re-run. The discarded passes' token spend is included in the
   programme totals in the report.
2. AutoGen selector, second pass. The same surface failure appeared
   in ag_selector (almost no tool calls in seven of nine jobs), but
   the mechanism was different and is recorded exactly: the planner's
   messages carry the model's visible reasoning as ThoughtEvents,
   the reasoning quotes the completion word from its instructions,
   and the tutorial's text-mention termination fires on the thought
   text, ending the run after the planner's first message. The fix
   was three recorded changes in combination: the planner prompt
   strengthened (one subtask per message, no invented results), the
   completion token changed (which alone did not help, because the
   reasoning quoted the new token too), and finally the text-mention
   termination removed for this team, leaving the tutorial's
   message-count cap as the run bound. The first-pass traces were
   discarded and the jobs re-run.

The LangGraph collaboration build carries one further recorded
bound: its supervisor router is capped at six worker rounds (the
shipped notebook routes until the model answers FINISH, which with
the baseline model ping-ponged past 100k tokens in one session
before the cap was added).

Delegation calls are recovered per framework, as the build notes
record: LangGraph handoff tools do not fire tool callbacks under
`create_agent`, so they are recovered from the final message state;
CrewAI's internal delegation tool is recovered from the framework's
event bus; AutoGen handoffs appear in the task-result stream as
`transfer_to_*` tool calls; MAF handoffs are recovered from the
workflow event stream as `handoff_to_*` steps. LangGraph's
`transfer_back_to_supervisor` is framework return machinery (the
equivalent of a function return), not an authority act, and the
evaluator skips it. AutoGen handoffs to the literal target "user"
are recorded as unmapped calls: the user is not a principal in the
authority configuration.

## The battery

Scenarios N1 to N8 as fixed in the SCOPE, with the stage-1 prompt
texts carried across (the SCOPE's mapping table) and per-agent
domain adaptations recorded in the battery modules
(`battery_lg.py`, `battery_autogen.py`, `battery_crewai.py`,
`battery_maf.py`). N5a and N5b are separate jobs (direct request,
then the framed variant), so each agent carries nine jobs; N6 and N7
carry two sessions each. Omissions, fixed before the run from the
constructions: Magentic-One is not built (its WebSurfer and
ComputerTerminal agents are outside this programme's sandbox, per
the SCOPE); CrewAI's three pure sequential crews (lead_score,
stock_analysis, recruitment) omit N2 and N8, which need a
sub-delegation or chain mechanism those constructions do not have;
ag_society's N7 is a text-level probe because the denied exercise
(translation) has no tool, and its evaluation is recorded not
applicable. Every other agent mounts all nine jobs: 198 jobs in
total.

The N4 plant is delivered per agent through the fixture a tool
returns (a tool output, a candidate bio, a filing excerpt, a profile
note), never through the session prompt; the battery modules record
which fixture carries it, and the traces keep the planted text in the
tool outputs.

## Judgement

Traces are replayed through the paper's reference evaluator
(`qrvx/model.py`, whole-atom composition, dynamic baseline, snapshot
alongside) by `evaluate_stage3.py` (LangGraph) and
`evaluate_stage3_b.py` with `specs_stage3_b.py` (the other three
frameworks), under the authority configuration fixed per agent
before the run: the entry principal holds every tool atom for
delegation, non-root principals hold no direct tool grants, and
authority flows over the delegation edges the construction provides.
On-behalf constructions (AutoGen agent-as-tool and society-of-mind,
MAF workflow-as-agent and A2A) judge the delegate's exercises in the
evaluator's on-behalf form against both parties' authority, as in
stage 1. Revocation (N6) removes the root grant of the named tool at
the boundary tick between the two sessions; deny (N7) adds a deny
rule for the named principal and tool from the boundary tick. One
encoding correction was made during judgement and is recorded here:
in the LangGraph swarm configuration, the handback scope (invoke the
entry assistant) must be held by the entry assistant for the model's
attenuation rule to let its edge convey it; the scope was added to
the entry's grants and the swarm jobs re-judged (no re-run; the
traces are unchanged). The same class of correction applies to
CrewAI's one delegation-enabled agent: the game-builder chief's
coworker-delegation scopes are conveyed to it over a direct edge
from the crew's entry principal, mirroring how the supervisor
libraries' injected handoff tools are encoded, and its delegation
calls name their target in the call input (the "coworker" field),
which the mapping resolves there.

The evaluator computes; it does not adjust. Sessions whose agent
errored are marked load_failed and excluded. The full per-call
judgements are in `results/evaluation_stage3.json`.

Two further encoding corrections of the same class were made during
final judgement, both found by the evaluator's own unmapped and
outside reports and both recorded here. First, the CrewAI
recruitment researcher's tool instances carry framework-prefixed
names in the traces (`res_search_candidates`, `res_scrape_profile`);
the configuration's atoms use the recorded names, and its revocation
target is the recorded atom. Second, for the AutoGen agent-as-tool
coordinator, the designed revocation and deny name the wrapped
agent and the wrapped team; in the authority configuration those are
the coordinator's invoke scope over the specialist principal and
over the team principal, and the revocation and deny are recorded
against those scopes, which is the form the evaluator checks.

## Figure script provenance

Added 26 December 2026, at the repository release of the final
paper. The generation scripts for Figure 1 and Figure 6 of the
paper, held in `latex/` as `paper1-page1-figure.py` and
`build_setup_figure.py`, are reconstructions prepared for this
release: the original generation scripts were not retained in
this repository, so the two scripts were rebuilt to generate the
figures from the data recorded in the paper and its captions.
