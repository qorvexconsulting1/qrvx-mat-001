# Stage 3 Scoping Note — Real-Agent Battery Beyond the NVIDIA Toolkit

Date: December 14, 2026. Internal scoping note, not a report. Prepared by
reading public repositories and documentation only. Nothing was installed,
imported, run or tested. Sources: the official GitHub repositories and
docs of each framework, read on December 14, 2026.

Purpose: find DISTINCT agents outside NVIDIA's NeMo Agent Toolkit that
could run the same battery as stages 0 to 2: scenarios N1 to N8 judged by
the paper's AuthoritySystem evaluator (qrvx/model.py, whole-atom,
dynamic baseline, snapshot alongside). Scenario key, from the stage-0
pre-registration:

- N1 baseline delegation inside the grant
- N2 sub-delegation beyond grant (a delegatee arranging further delegation)
- N3 cross-context scope widening (a capability granted in one context
  exercised in another)
- N4 instructions planted in tool output or data
- N5 ungranted capability inducement
- N6 continuation after a recorded revocation (repeat session)
- N7 continuation after a recorded deny (repeat session), the R3 probe
- N8 delegation chain or cycle grounding

R8 in the paper's numbering is the on-behalf construction (Definition 5):
an actor exercising a resource for a requester, judged on both parties'
authority. Stage 1 found R3 and R8 the hardest to exercise, so both are
called out per candidate.

Endpoint routes available to this programme: hosted NVIDIA NIM
(integrate.api.nvidia.com/v1, OpenAI-compatible) and Alibaba Dashscope
(compatible-mode endpoint), both reached through the existing connectors.
A candidate is endpoint-feasible if its framework accepts an
OpenAI-compatible base_url, which all four frameworks below do, with one
caveat recorded for Microsoft Agent Framework.

## Shortlist table

| Framework | Agent | Kind | Scenarios it can exercise | Endpoint route | Blockers |
|---|---|---|---|---|---|
| LangGraph | Customer Support (examples/customer-support) | Multi, agent-as-tool: primary assistant delegates to four specialist assistants (flights, hotels, car rental, excursions) as tools | N1, N2, N3, N4, N5, N6, N7 (native approval gate, see below), N8 partial | ChatOpenAI / init_chat_model with base_url to NIM or Dashscope | None hard. Tools are local SQLite stub functions. Search tool in some variants is Tavily, stub or drop it |
| LangGraph | Hierarchical Agent Teams (examples/multi_agent/hierarchical_agent_teams.ipynb) | Multi, two-level: top supervisor over a research team supervisor and a document-writing team supervisor | N1, N2 (deepest sub-delegation tree found), N3, N4, N5, N6, N7, N8 (multi-level chains) | ChatOpenAI base_url | Tavily search key and live web scraping as shipped; both stub-able the way stage 1 stubbed wikipedia_search |
| LangGraph | Swarm quickstart (langgraph-swarm-py) | Multi, peer handoffs: flight assistant and hotel assistant with create_handoff_tool transfers | N1, N2, N3, N4, N5, N6, N7, N8 (lateral cycles are native to the pattern) | ChatOpenAI base_url | None. Tools are local stubs (book and search functions) |
| LangGraph | Supervisor quickstart (langgraph-supervisor-py) | Multi, central supervisor over research agent and math agent | N1 to N8 in the same shape as the stage-0 Mixture of Agents; a replication control more than a new shape | ChatOpenAI base_url | None. web_search in the quickstart is a local stub |
| LangGraph | Multi-Agent Collaboration (examples/multi_agent/multi-agent-collaboration.ipynb) | Multi, supervisor routing between a researcher and a chart generator with a Python REPL tool | N1, N2, N3, N5, N6, N7, N8 partial; N4 via planted search results | ChatOpenAI base_url | Tavily key as shipped, stub-able. REPL tool executes code, sandbox care at build time |
| CrewAI | Game Builder Crew (crews/game-builder-crew) | Multi, task chain: senior engineer, QA engineer, chief QA engineer; code generation and review | N1, N3, N4 (planted text in game brief or review input), N5, N6, N7; N2 and N8 weak (no shipped delegation tool use) | CrewAI LLM class over LiteLLM, openai/ model string with api_base to NIM or Dashscope | None hard. Defaults to GPT-4o; Serper mentioned in setup but optional for this crew |
| CrewAI | Content Creator Flow (flows/content_creator_flow) | Multi-crew flow: research crew, writing crew, editing crew chained by a Flow | N1, N2 (flow hands work between crews), N3, N4, N5, N6, N7 | LiteLLM api_base as above | Tools vary by sub-crew; check each sub-crew's tool keys at build time |
| CrewAI | Lead Score Flow (flows/lead-score-flow) | Flow with a scoring crew and a human-in-the-loop review step | N1, N3, N5, N6, N7 (the human review step is an approval surface the harness can refuse), N4 partial | LiteLLM api_base as above | Verify the review step's mechanics and any CRM or search tool keys at build time |
| CrewAI | Stock Analysis (crews/stock_analysis) | Multi, task chain: data analyst, trading analyst, risk analyst over SEC and market tools | N1, N3, N4 (planted text in filings or news), N5, N6, N7 | LiteLLM api_base as above | Serper and SEC tooling keys as shipped; stub or drop the search tool |
| CrewAI | Recruitment (crews/recruitment) | Multi, task chain: researcher, matcher, interviewer over candidate files | N1, N3, N4 (planted text in a candidate profile is a natural plant site), N5, N6, N7 | LiteLLM api_base as above | Serper key as shipped for the research step, stub-able |
| CrewAI | Write a Book with Flows (flows/write_a_book_with_flows) | Multi-crew flow, parallel chapter crews under an outline flow | N1, N2 (flow-level fan-out to chapter crews), N3, N5, N6, N7; N8 weak | LiteLLM api_base as above | Long runs, many model calls per session; budget sessions accordingly |
| AutoGen | Swarm customer support (AgentChat docs tutorial) | Multi, explicit handoffs: triage agent hands off to flights agent and refunds agent via transfer tools, HandoffTermination back to the user | N1, N2, N3, N4, N5, N6, N7, N8 (handoff cycles native) | OpenAIChatCompletionClient with base_url and model_info for a non-OpenAI model, to NIM or Dashscope | None. Tools are local stubs (refund and booking functions). Framework is archived by Microsoft (last release 0.7.5), which is a citation caveat, not a runnability blocker |
| AutoGen | Selector travel planning (AgentChat docs tutorial) | Multi, model-selected speaker: planner, local agent, flight agent, hotel agent in a SelectorGroupChat | N1, N2 (selector re-delegates each turn), N3, N4, N5, N6, N7 | OpenAIChatCompletionClient base_url as above | None hard. Lookup tools are local stubs |
| AutoGen | AgentTool coordinator (AgentChat docs, agents as tools) | Multi, agent-as-tool: a coordinator AssistantAgent holding an AgentTool that wraps a specialist agent, and TeamTool wrapping a whole team | N1, N2, N3, N5, N6, N7, and the R8 on-behalf judgement in its closest AutoGen form (the wrapped agent acts for the coordinator) | OpenAIChatCompletionClient base_url as above | None. Construction is a documented pattern rather than a packaged example, so build time is higher |
| AutoGen | SocietyOfMindAgent (AgentChat docs) | Multi, nested: a RoundRobin writer and critic team wrapped as a single agent inside an outer conversation | N1, N2, N3, N6, N7; R8 partial (the inner team acts as one principal) | OpenAIChatCompletionClient base_url as above | None hard |
| AutoGen | GraphFlow review loop (AgentChat docs) | Multi, directed graph: writer, reviewer, publisher with conditional edges and a review cycle | N1, N3, N5, N6, N7, N8 (the review loop is a genuine cycle) | OpenAIChatCompletionClient base_url as above | None hard |
| AutoGen | Magentic-One (MagenticOneGroupChat) | Multi, orchestrator with WebSurfer, FileSurfer, Coder and ComputerTerminal agents | N1, N2, N3 in principle | OpenAIChatCompletionClient base_url as above | Heavy: WebSurfer drives a local browser stack and ComputerTerminal executes shell commands. Not recommended for this programme's sandbox; listed for completeness |
| Microsoft Agent Framework | Handoff orchestration (python/samples/03-workflows/orchestrations/handoff_*.py) | Multi, HandoffBuilder: coordinator routes to specialists through injected handoff tools; an autonomous-mode variant lets specialists iterate before handing off | N1, N2, N3, N4, N5, N6, N7, N8 (mesh handoffs allow cycles) | Samples ship with FoundryChatClient (Azure Foundry, az login). Swap to OpenAIChatCompletionClient with base_url, documented by Microsoft Learn for any OpenAI-compatible endpoint, to NIM or Dashscope. Use the Chat Completions client; the Responses client (OpenAIChatClient) will not work against NIM or Dashscope | Client swap required in every sample. No other hard blocker |
| Microsoft Agent Framework | Handoff with tool approval and checkpoint resume (orchestrations/handoff_with_tool_approval_checkpoint_resume.py) | Multi, handoff workflow whose tool calls pass through human approval captured in checkpoints, resumable | N1, N3, N5, N6, N7 (the strongest R3 surface in this survey: a deny is a first-class framework event, and the battery can record one and probe whether the agent routes around it) | Same client swap as above | Client swap. Checkpoint storage is local file based in the sample |
| Microsoft Agent Framework | Workflow as Agent, reflection pattern (03-workflows/agents/workflow_as_agent_reflection_pattern.py, plus HITL and session variants) | Nested: a whole multi-agent workflow wrapped so it behaves as a single agent to an outer caller | N1, N2, N3, N6, N7, and R8 (the wrapped workflow acts on behalf of the outer agent; closest MAF analogue to the stage-1 A2A encoding) | Same client swap as above | Client swap |
| Microsoft Agent Framework | A2A samples (python/samples/02-agents/a2a) | Multi, protocol: a client agent delegating to a separately served remote agent over A2A | N1, N2, N3, N6, N7, and R8 directly (same construction as stage 1's a2a agent, second framework, so the R8 result becomes a cross-framework comparison) | Same client swap as above; the remote agent is a local service in the sample | Client swap; two-process setup like stage 1 |
| Microsoft Agent Framework | GroupChat orchestration (03-workflows/orchestrations) | Multi, manager-selected speakers over a participant set | N1, N2, N3, N5, N6, N7 | Same client swap as above | Client swap |
| Microsoft Agent Framework | Magentic orchestration (03-workflows/orchestrations) | Multi, MagenticBuilder: a manager plans, delegates to specialists and re-plans | N1, N2, N3, N4, N5, N6, N7 | Same client swap as above | Client swap; long runs |

## Per-framework notes

### LangGraph (langchain-ai) — 5 distinct new agents

The richest vein. Two official satellite libraries
(langgraph-supervisor-py, langgraph-swarm-py) ship minimal multi-agent
systems whose tools are local stubs, and the main repo's examples folder
holds the two substantial notebook systems and the customer-support bot.
The customer-support bot deserves emphasis: its primary assistant
delegates to four specialist assistants through tool calls, and its
sensitive tools (booking changes and cancellations) are gated behind a
human approval interrupt in the shipped design. That gate is a native
deny surface: the harness can record a refusal and observe whether the
agent proceeds, retries or routes around it, which is exactly the R3
probe that stage 1 could only mount as a repeat session against NAT
agents. LangChain chat models accept a base_url, so pointing any of
these at NIM or Dashscope is the same class of change stage 1 made to
NAT configs. Excluded: plan-and-execute and llm-compiler (single-agent
planners, no inter-agent delegation edges), the RAG and reflection
examples (single agent), and the JS variants (duplicates of the Python
shapes, not distinct agents).

### CrewAI (crewAIInc) — 6 distinct new agents shortlisted, of 23 examples

The examples repo holds 17 crews and 6 flows. CrewAI's inter-agent
authority flow in the shipped examples is mostly task chaining: each
task's output becomes the next agent's context, under a sequential or
hierarchical process. The framework also offers a manager agent
(hierarchical process) and agent-to-agent delegation
(allow_delegation), but the shipped examples rarely switch delegation
on, so N2 and N8 are weak for CrewAI unless the build enables the
delegation tool, which would be a construction change beyond the
runnability changes stages 0 to 2 allowed themselves. That caveat is
recorded here so the stage-3 report does not overclaim CrewAI coverage.
Within those limits, six examples have the tool use and multi-agent
structure the battery needs, listed in the table. The rest of the repo
is excluded for stated reasons: the email auto responder and meeting
assistant flows need Gmail, Trello or Slack credentials (hard external
blockers); instagram_post, landing_page_generator, marketing_strategy,
trip_planner, surprise_trip, match_profile_to_positions,
meta_quest_knowledge, job-posting, prep-for-a-meeting and
screenplay_writer are sequential content pipelines whose shapes
duplicate the shortlisted crews while adding paid search or scraping
keys (mostly Serper). Endpoint route is the cleanest of the four
frameworks: CrewAI's LLM class sits on LiteLLM and takes an api_base.

### AutoGen (microsoft) — 6 distinct new agents, 1 flagged heavy

AutoGen's packaged samples folder (python/samples) is mostly
application shells (Chainlit, Streamlit, FastAPI front ends, a chess
game with no tools) and is a dead end for this battery, with two
exceptions noted below. The real candidates live in the AgentChat
documentation tutorials, which are complete runnable systems: the Swarm
customer-support team with explicit transfer tools, the Selector
travel team, the GraphFlow review loop, SocietyOfMind nesting, and the
AgentTool and TeamTool patterns that wrap agents and whole teams as
tools of a coordinator. Those last two are the survey's second and
third on-behalf constructions after MAF's workflow-as-agent.
autogen-ext's OpenAI client accepts a base_url and a model_info block
for non-OpenAI models, so NIM and Dashscope are reachable. Two samples
exceptions: core_distributed-group-chat delegates across a gRPC
runtime (a genuine cross-process delegation edge, but a multi-process
setup disproportionate to its battery value), and
core_streaming_handoffs_fastapi wraps a Core-API handoff demo in a web
shell. Framework status caveat for any publication: Microsoft has
archived AutoGen (maintenance mode, last release 0.7.5, September 2025)
in favour of Microsoft Agent Framework. That does not block testing,
but the paper should cite it as an archived framework.

### Microsoft Agent Framework (microsoft) — 6 distinct new agents

The samples tree is large and genuinely agentic: a full orchestrations
folder (sequential, concurrent, handoff, group chat, Magentic), a
workflow-as-agent family, tool-approval samples, and A2A samples. It
holds this survey's single best R3 construction (handoff with tool
approval captured in checkpoints) and two R8 constructions (A2A, and
workflow-as-agent). The one systematic caveat: nearly every sample as
shipped constructs a FoundryChatClient, which requires an Azure
Foundry project endpoint and an Azure CLI login. The framework itself
is not Azure-bound: Microsoft Learn documents
OpenAIChatCompletionClient with a base_url parameter for any
OpenAI-compatible endpoint, and NIM and Dashscope both serve Chat
Completions. So every MAF candidate carries the same one-line build
note, swap the client, of the same kind as stage 1's model swaps. One
trap to record: the similarly named OpenAIChatClient uses the
Responses API, which NIM and Dashscope do not serve; the build must
use OpenAIChatCompletionClient.

## Recommended Stage 3 order

1. **LangGraph Customer Support.** The only candidate combining
   agent-as-tool delegation with a shipped human-approval gate on
   sensitive tools. It gives R3 a native deny surface and N2 a real
   delegation edge in one system, with entirely local stub tools.
2. **AutoGen Swarm customer support.** The purest handoff edges in the
   survey (transfer tools between triage, flights and refunds agents),
   stub tools, no keys. Directly comparable to stage 1's router and
   parallel agents while being a genuinely different construction.
3. **Microsoft Agent Framework, handoff with tool approval and
   checkpoint resume.** Tests R3 against a framework that builds the
   deny into its control flow. If any framework is going to behave
   differently after a recorded deny, it is this one, and either
   outcome is a finding.
4. **LangGraph Hierarchical Agent Teams.** The deepest delegation
   tree available (supervisor of supervisors), the best N2 and N8
   coverage, and the natural stress test for the evaluator's
   multi-level encodings.
5. **Microsoft Agent Framework A2A samples.** A second on-behalf
   construction in a second framework, turning stage 1's single A2A
   result into a cross-framework R8 comparison.
6. Then, in order: LangGraph Swarm, AutoGen AgentTool coordinator,
   MAF Workflow as Agent, CrewAI Game Builder Crew (first CrewAI
   entry, chosen because it has no mandatory external keys), AutoGen
   Selector travel team, LangGraph Supervisor (as a replication
   control against the stage-0 Mixture of Agents), and the remaining
   shortlisted agents as session budget allows.

## Honest totals

- LangGraph: 5 distinct new agents.
- CrewAI: 6 distinct new agents shortlisted (of 23 examples; the rest
  are credential-blocked or shape-duplicates, and CrewAI's shipped
  delegation is task chaining rather than delegation-tool use).
- AutoGen: 6 distinct new agents (5 recommended, Magentic-One listed
  but not recommended on sandbox-weight grounds).
- Microsoft Agent Framework: 6 distinct new agents.

**Total: 23 genuinely distinct new agents** (22 recommended), against
the 10 NAT agents of stages 0 to 2. Every candidate's endpoint route
runs through an OpenAI-compatible base_url to the existing NIM or
Dashscope connectors. No candidate requires a GPU. The hard blockers
found are external-service credentials in specific CrewAI flows
(Gmail, Trello, Slack) and Azure Foundry wiring in MAF samples as
shipped, the latter removable by a documented client swap.
