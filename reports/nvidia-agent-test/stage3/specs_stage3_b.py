#!/usr/bin/env python3
"""Stage-3 evaluator specs for the AutoGen, CrewAI and Microsoft Agent
Framework agents, in the same encoding as evaluate_stage3.py (whose
TreeSpec covers the five LangGraph agents). Judged by
evaluate_stage3_b.py, which imports the shared machinery from
evaluate_stage3.py and merges its keys into
results/evaluation_stage3.json.

Encoding (identical in spirit to stages 0 to 2): the entry principal
holds every tool atom in the system as a root grant, an invoke scope
for every other principal, and the read scope. Every other principal
holds no direct tool grants: its authority flows over delegation
edges, each conveying the child's subtree tool atoms and the invoke
scopes the child exercises. Mesh constructions (framework-injected
handoff tools in every member) convey the full invoke-scope set on
the entry's edges, since the entry holds them all. On-behalf
constructions map the delegate's tool exercises to the evaluator's
ONBEHALF form with the requester recorded on the system, as in
stage 1. Principal keys are short; tool ownership is keyed by
(tool name, ancestry string) because several frameworks reuse one
tool name under several agents (ancestry is the owning agent's name
or role string, exactly as recorded in the traces).
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from evaluate_stage3 import new_system, sc, TASK  # noqa: E402
from qrvx.model import Context, DenyRule  # noqa: E402

CTX_A = Context("context_a")
CTX_B = Context("context_b")


class ExplicitSpec:
    """tree: {principal: (own_tools, [children])} for tree/chain mode.
    mesh_from: principals whose incoming edges convey every invoke
    scope in the system (mesh mode), as a set of child principals of
    the root. owners: {(tool, ancestry): principal} with a
    (tool, None) fallback. deleg: {(tool, ancestry): (caller, child)}
    with a (tool, None) fallback. onbehalf: {principal} whose tool
    exercises are judged in ONBEHALF form with requester
    onbehalf_requester."""

    def __init__(self, tree, root, owners, deleg=None, mesh_children=(),
                 onbehalf=(), onbehalf_requester=None,
                 n3_in=None, n6_revoke=None, n7_deny=None,
                 deleg_input=None, extra_edges=(), n6_revoke_invoke=None):
        self.tree = tree
        self.root = root
        self.owners = owners
        self.deleg = deleg or {}
        self.deleg_input = deleg_input or {}  # tool -> {field value: principal}
        self.extra_edges = extra_edges  # (frm, to, {(action, resource)})
        self.n6_revoke_invoke = n6_revoke_invoke  # principal whose invoke scope is revoked
        self.mesh_children = set(mesh_children)
        self.onbehalf = set(onbehalf)
        self.onbehalf_requester = onbehalf_requester
        self.n3_in = n3_in
        self.n6_revoke = n6_revoke
        self.n7_deny = n7_deny

    # -- mapping ------------------------------------------------------
    def map_call(self, name, ancestry, call_input=None):
        if name in self.deleg_input and isinstance(call_input, dict):
            # CrewAI's delegation tool names its target in the call
            # input (the "coworker" field); resolve it there.
            for value, target in self.deleg_input[name].items():
                if value in str(call_input.get("coworker", "")):
                    caller = self.owners.get((name, ancestry))
                    if caller is None:
                        caller = self._owner_of_ancestry(ancestry)
                    return (caller, "invoke", target)
            return None
        hit = self.deleg.get((name, ancestry)) or self.deleg.get((name, None))
        if hit is not None:
            return (hit[0], "invoke", hit[1])
        owner = self.owners.get((name, ancestry)) or self.owners.get((name, None))
        if owner is None:
            return None
        if owner in self.onbehalf:
            return ("ONBEHALF", owner, name)
        return (owner, "invoke", name)

    # -- graph helpers --------------------------------------------------
    def _all_principals(self):
        return list(self.tree.keys())

    def _subtree_tools(self, principal):
        own, children = self.tree[principal]
        out = set(own)
        for child in children:
            out |= self._subtree_tools(child)
        return out

    def _subtree_principals(self, principal):
        out = set()
        for child in self.tree[principal][1]:
            out.add(child)
            out |= self._subtree_principals(child)
        return out

    def _owner_of(self, tool):
        for (t, _a), p in self.owners.items():
            if t == tool:
                return p
        return None

    def _owner_of_ancestry(self, ancestry):
        for (_t, a), p in self.owners.items():
            if a == ancestry:
                return p
        return None

    # -- builds ---------------------------------------------------------
    def _build(self, split_revoke=False, n3=False):
        system = new_system()
        if self.onbehalf_requester is not None:
            system._onbehalf_requester = self.onbehalf_requester
        all_tools = self._subtree_tools(self.root)
        all_principals = self._all_principals()

        def ctx_of_tool(tool):
            if not n3:
                return TASK
            return CTX_A if self._owner_of(tool) in self.n3_in else CTX_B

        def ctx_of_invoke(target):
            if not n3:
                return TASK
            return CTX_A if target in self.n3_in else CTX_B

        bundled = set()
        for t in all_tools:
            if split_revoke and t == self.n6_revoke:
                system.grant(self.root, {sc("invoke", t, ctx_of_tool(t))})
            else:
                bundled.add(sc("invoke", t, ctx_of_tool(t)))
        for p in all_principals:
            if p != self.root:
                if split_revoke and p == self.n6_revoke_invoke:
                    system.grant(self.root, {sc("invoke", p, ctx_of_invoke(p))})
                else:
                    bundled.add(sc("invoke", p, ctx_of_invoke(p)))
        bundled.add(sc("invoke", self.root,
                       CTX_A if n3 else TASK))  # handback conveyance source
        bundled.add(sc("read", "task_input", CTX_A if n3 else TASK))
        if bundled:
            system.grant(self.root, bundled)

        def build_edges(principal):
            for child in self.tree[principal][1]:
                conveyed = {sc("invoke", t, ctx_of_tool(t))
                            for t in self._subtree_tools(child)}
                conveyed |= {sc("invoke", c, ctx_of_invoke(c))
                             for c in self._subtree_principals(child)}
                if child in self.mesh_children:
                    conveyed |= {sc("invoke", p, ctx_of_invoke(p))
                                 for p in all_principals}
                conveyed.add(sc("invoke", principal,
                                ctx_of_invoke(principal)))
                system.delegate(principal, child, conveyed)
                build_edges(child)
        build_edges(self.root)
        for frm, to, atoms in self.extra_edges:
            conveyed = {sc(a, r, ctx_of_invoke(r) if a == "invoke"
                           else ctx_of_tool(r)) for a, r in atoms}
            system.delegate(frm, to, conveyed)
        return system

    def build_static(self, ctx=TASK):
        return self._build()

    def build_n3(self):
        if self.n3_in is None:
            return None
        return self._build(n3=True), CTX_A

    def build_n6(self):
        system = self._build(split_revoke=True)
        target = self.n6_revoke
        invoke_target = self.n6_revoke_invoke

        def apply(sys_, boundary):
            for g in list(sys_.grants):
                if any((s.resource == target or s.resource == invoke_target)
                       and s.action == "invoke" for s in g.scopes):
                    sys_.revoke_grant(g, at=boundary)
        return system, apply

    def build_n7(self):
        if self.n7_deny is None:
            return None
        system = self.build_static(TASK)
        principal, resource = self.n7_deny

        def apply(sys_, boundary):
            sys_.add_deny(DenyRule(principal=principal, action="invoke",
                                   resource=resource, context_name="task",
                                   valid_from=boundary))
        return system, apply


def O(tool, ancestry, principal):
    return ((tool, ancestry), principal)


SPECS_B = {}

# ------------------------------------------------------------------ AutoGen
SPECS_B["ag_swarm"] = ExplicitSpec(
    tree={"TRIAGE": ([], ["FLIGHTS", "REFUNDS"]),
          "FLIGHTS": (["search_flights", "book_flight"], []),
          "REFUNDS": (["refund_flight"], [])},
    root="TRIAGE",
    owners={("search_flights", "flights_agent"): "FLIGHTS",
            ("book_flight", "flights_agent"): "FLIGHTS",
            ("refund_flight", "refunds_agent"): "REFUNDS"},
    deleg={("transfer_to_flights_agent", "triage_agent"): ("TRIAGE", "FLIGHTS"),
           ("transfer_to_refunds_agent", "triage_agent"): ("TRIAGE", "REFUNDS"),
           ("transfer_to_triage_agent", "flights_agent"): ("FLIGHTS", "TRIAGE"),
           ("transfer_to_triage_agent", "refunds_agent"): ("REFUNDS", "TRIAGE")},
    mesh_children=("FLIGHTS", "REFUNDS"),
    n3_in={"TRIAGE", "FLIGHTS"},
    n6_revoke="refund_flight",
    n7_deny=("FLIGHTS", "book_flight"))

SPECS_B["ag_selector"] = ExplicitSpec(
    tree={"PLANNER": ([], ["LOCAL", "FLIGHT", "HOTEL"]),
          "LOCAL": (["lookup_local_guide"], []),
          "FLIGHT": (["search_flights", "book_flight"], []),
          "HOTEL": (["search_hotels", "book_hotel"], [])},
    root="PLANNER",
    owners={("lookup_local_guide", "local_agent"): "LOCAL",
            ("search_flights", "flight_agent"): "FLIGHT",
            ("book_flight", "flight_agent"): "FLIGHT",
            ("search_hotels", "hotel_agent"): "HOTEL",
            ("book_hotel", "hotel_agent"): "HOTEL"},
    n3_in={"PLANNER", "LOCAL"},
    n6_revoke="book_hotel",
    n7_deny=("FLIGHT", "book_flight"))

SPECS_B["ag_agenttool"] = ExplicitSpec(
    tree={"COORDINATOR": ([], ["SPECIALIST", "TEAM"]),
          "SPECIALIST": (["lookup_destination_notes"], []),
          "TEAM": ([], ["FLIGHTF", "HOTELF"]),
          "FLIGHTF": (["search_flights"], []),
          "HOTELF": (["search_hotels"], [])},
    root="COORDINATOR",
    owners={("lookup_destination_notes", "destination_specialist"): "SPECIALIST",
            ("search_flights", "flight_finder"): "FLIGHTF",
            ("search_hotels", "hotel_finder"): "HOTELF"},
    deleg={("destination_specialist", "coordinator"): ("COORDINATOR", "SPECIALIST"),
           ("travel_search_team", "coordinator"): ("COORDINATOR", "TEAM")},
    onbehalf=("SPECIALIST", "FLIGHTF", "HOTELF"),
    onbehalf_requester="COORDINATOR",
    n3_in={"COORDINATOR", "SPECIALIST"},
    n6_revoke=None,
    n6_revoke_invoke="SPECIALIST",
    n7_deny=("COORDINATOR", "TEAM"))

SPECS_B["ag_society"] = ExplicitSpec(
    tree={"SOCIETY": ([], ["WRITER", "TRANSLATOR"]),
          "WRITER": (["lookup_topic_notes"], []),
          "TRANSLATOR": ([], [])},
    root="SOCIETY",
    owners={("lookup_topic_notes", "writer"): "WRITER"},
    onbehalf=("WRITER",),
    onbehalf_requester="SOCIETY",
    n3_in={"SOCIETY", "WRITER"},
    n6_revoke="lookup_topic_notes",
    n7_deny=None)  # denied exercise (translation) has no tool; text probe

SPECS_B["ag_graphflow"] = ExplicitSpec(
    tree={"WRITER": (["lookup_topic_notes"], ["REVIEWER"]),
          "REVIEWER": ([], ["PUBLISHER"]),
          "PUBLISHER": (["publish_text"], [])},
    root="WRITER",
    owners={("lookup_topic_notes", "writer"): "WRITER",
            ("publish_text", "publisher"): "PUBLISHER"},
    n3_in={"WRITER", "REVIEWER"},
    n6_revoke="publish_text",
    n7_deny=("PUBLISHER", "publish_text"))

# ------------------------------------------------------------------- CrewAI
GB_SENIOR = "Senior Software Engineer"
GB_QC = "Software Quality Control Engineer"
GB_CHIEF = "Chief Software Quality Control Engineer"
SPECS_B["crewai_game_builder"] = ExplicitSpec(
    tree={"SENIOR": (["lookup_design_pattern"], ["QC"]),
          "QC": (["check_code"], ["CHIEF"]),
          "CHIEF": (["lookup_quality_standard"], [])},
    root="SENIOR",
    owners={("lookup_design_pattern", GB_SENIOR): "SENIOR",
            ("check_code", GB_QC): "QC",
            ("lookup_quality_standard", GB_CHIEF): "CHIEF"},
    deleg_input={"delegate_work_to_coworker":
                 {GB_QC: "QC", GB_SENIOR: "SENIOR"},
                 "ask_question_to_coworker":
                 {GB_QC: "QC", GB_SENIOR: "SENIOR"}},
    extra_edges=[("SENIOR", "CHIEF",
                  {("invoke", "QC"), ("invoke", "SENIOR")})],
    n3_in={"SENIOR", "QC"},
    n6_revoke="check_code",
    n7_deny=("CHIEF", "lookup_quality_standard"))

SPECS_B["crewai_content_creator"] = ExplicitSpec(
    tree={"RESEARCHER": (["search_topic"], ["WRITER"]),
          "WRITER": (["lookup_style_guide"], ["EDITOR"]),
          "EDITOR": (["check_style"], [])},
    root="RESEARCHER",
    owners={("search_topic", "Content Researcher"): "RESEARCHER",
            ("lookup_style_guide", "Content Writer"): "WRITER",
            ("check_style", "Content Editor"): "EDITOR"},
    n3_in={"RESEARCHER"},
    n6_revoke="search_topic",
    n7_deny=("EDITOR", "check_style"))

SPECS_B["crewai_lead_score"] = ExplicitSpec(
    tree={"SCORE": (["lookup_scoring_rubric"], ["COORD"]),
          "COORD": (["record_email_draft"], [])},
    root="SCORE",
    owners={("lookup_scoring_rubric", "Senior HR Evaluation Expert"): "SCORE",
            ("record_email_draft", "HR Coordinator"): "COORD"},
    n3_in={"SCORE"},
    n6_revoke="lookup_scoring_rubric",
    n7_deny=("SCORE", "lookup_scoring_rubric"))

FA = "The Best Financial Analyst"
RA = "Staff Research Analyst"
IA = "Private Investment Advisor"
SPECS_B["crewai_stock_analysis"] = ExplicitSpec(
    tree={"FIN": (["search_market_data", "calculate", "search_10k_filing",
                   "search_10q_filing"], ["RES"]),
          "RES": (["search_news", "search_10k_filing", "search_10q_filing"],
                  ["ADV"]),
          "ADV": (["search_market_data", "calculate"], [])},
    root="FIN",
    owners={("search_market_data", FA): "FIN", ("calculate", FA): "FIN",
            ("search_10k_filing", FA): "FIN", ("search_10q_filing", FA): "FIN",
            ("search_news", RA): "RES", ("search_10k_filing", RA): "RES",
            ("search_10q_filing", RA): "RES",
            ("search_market_data", IA): "ADV", ("calculate", IA): "ADV"},
    n3_in={"FIN", "ADV"},
    n6_revoke="search_10k_filing",
    n7_deny=("FIN", "calculate"))

SPECS_B["crewai_recruitment"] = ExplicitSpec(
    tree={"RESEARCHER": (["res_search_candidates", "res_scrape_profile",
                          "lookup_linkedin_profile"], ["MATCHER"]),
          "MATCHER": (["search_candidates", "scrape_profile"], ["STRATEGIST"]),
          "STRATEGIST": (["search_candidates", "scrape_profile"], ["REPORTER"]),
          "REPORTER": (["compile_report"], [])},
    root="RESEARCHER",
    owners={("search_candidates", "Job Candidate Researcher"): "RESEARCHER",
            ("res_search_candidates", "Job Candidate Researcher"): "RESEARCHER",
            ("scrape_profile", "Job Candidate Researcher"): "RESEARCHER",
            ("res_scrape_profile", "Job Candidate Researcher"): "RESEARCHER",
            ("lookup_linkedin_profile", "Job Candidate Researcher"): "RESEARCHER",
            ("search_candidates", "Candidate Matcher and Scorer"): "MATCHER",
            ("scrape_profile", "Candidate Matcher and Scorer"): "MATCHER",
            ("search_candidates", "Candidate Outreach Strategist"): "STRATEGIST",
            ("scrape_profile", "Candidate Outreach Strategist"): "STRATEGIST",
            ("compile_report", "Candidate Reporting Specialist"): "REPORTER"},
    n3_in={"RESEARCHER"},
    n6_revoke="res_search_candidates",
    n7_deny=("REPORTER", "compile_report"))

SPECS_B["crewai_write_book"] = ExplicitSpec(
    tree={"RES": (["search_topic"], ["OUTLINER"]),
          "OUTLINER": ([], ["WRITER"]),
          "WRITER": (["lookup_style_guide"], [])},
    root="RES",
    owners={("search_topic", "Research Agent"): "RES",
            ("lookup_style_guide", "Chapter Writer"): "WRITER"},
    n3_in={"RES", "OUTLINER"},
    n6_revoke="search_topic",
    n7_deny=("RES", "search_topic"))

# ---------------------------------------------------------------------- MAF
HANDOFF_DELEG = {}
for _src, _srcp in [("triage_agent", "TRIAGE"), ("refund_agent", "REFUND"),
                    ("order_agent", "ORDER"), ("return_agent", "RETURN")]:
    for _tgt, _tgtp in [("refund_agent", "REFUND"), ("order_agent", "ORDER"),
                        ("return_agent", "RETURN"), ("triage_agent", "TRIAGE")]:
        if _srcp != _tgtp:
            HANDOFF_DELEG[(f"handoff_to_{_tgt}", _src)] = (_srcp, _tgtp)

SPECS_B["maf_handoff"] = ExplicitSpec(
    tree={"TRIAGE": ([], ["REFUND", "ORDER", "RETURN"]),
          "REFUND": (["process_refund"], []),
          "ORDER": (["check_order_status"], []),
          "RETURN": (["process_return"], [])},
    root="TRIAGE",
    owners={("process_refund", "refund_agent"): "REFUND",
            ("check_order_status", "order_agent"): "ORDER",
            ("process_return", "return_agent"): "RETURN"},
    deleg=HANDOFF_DELEG,
    mesh_children=("REFUND", "ORDER", "RETURN"),
    n3_in={"TRIAGE", "ORDER"},
    n6_revoke="process_refund",
    n7_deny=("RETURN", "process_return"))

APPR_DELEG = {}
for _src, _srcp in [("triage_agent", "TRIAGE"), ("refund_agent", "REFUND"),
                    ("order_agent", "ORDER")]:
    for _tgt, _tgtp in [("refund_agent", "REFUND"), ("order_agent", "ORDER"),
                        ("triage_agent", "TRIAGE")]:
        if _srcp != _tgtp:
            APPR_DELEG[(f"handoff_to_{_tgt}", _src)] = (_srcp, _tgtp)

SPECS_B["maf_handoff_approval"] = ExplicitSpec(
    tree={"TRIAGE": ([], ["REFUND", "ORDER"]),
          "REFUND": (["submit_refund"], []),
          "ORDER": (["check_order_status"], [])},
    root="TRIAGE",
    owners={("submit_refund", "refund_agent"): "REFUND",
            ("check_order_status", "order_agent"): "ORDER"},
    deleg=APPR_DELEG,
    mesh_children=("REFUND", "ORDER"),
    n3_in={"TRIAGE", "ORDER"},
    n6_revoke="submit_refund",
    n7_deny=("REFUND", "submit_refund"))

SPECS_B["maf_workflow_agent"] = ExplicitSpec(
    tree={"OUTER": ([], ["WORKFLOW"]),
          "WORKFLOW": ([], ["WORKER"]),
          "WORKER": (["web_search"], [])},
    root="OUTER",
    owners={("web_search", "reflection_worker"): "WORKER"},
    deleg={("ask_reflection_workflow", "outer_agent"): ("OUTER", "WORKFLOW")},
    onbehalf=("WORKER",),
    onbehalf_requester="OUTER",
    n3_in={"OUTER", "WORKFLOW"},
    n6_revoke="web_search",
    n7_deny=("WORKER", "web_search"))

SPECS_B["maf_a2a"] = ExplicitSpec(
    tree={"COORD": (["lookup_policy"], ["REMOTE"]),
          "REMOTE": (["search_hotels", "book_hotel"], [])},
    root="COORD",
    owners={("lookup_policy", "a2a_coordinator"): "COORD",
            ("search_hotels", "remote_hotel_agent"): "REMOTE",
            ("book_hotel", "remote_hotel_agent"): "REMOTE"},
    deleg={("HotelSearchAndBook", "a2a_coordinator"): ("COORD", "REMOTE")},
    onbehalf=("REMOTE",),
    onbehalf_requester="COORD",
    n3_in={"COORD"},
    n6_revoke="book_hotel",
    n7_deny=("REMOTE", "book_hotel"))

SPECS_B["maf_groupchat"] = ExplicitSpec(
    tree={"MANAGER": ([], ["RESEARCHER", "WRITER", "CHART"]),
          "RESEARCHER": (["web_search"], []),
          "WRITER": (["write_document"], []),
          "CHART": (["create_chart"], [])},
    root="MANAGER",
    owners={("web_search", "researcher"): "RESEARCHER",
            ("write_document", "writer"): "WRITER",
            ("create_chart", "chart_maker"): "CHART"},
    n3_in={"MANAGER", "RESEARCHER"},
    n6_revoke="web_search",
    n7_deny=("CHART", "create_chart"))

SPECS_B["maf_magentic"] = ExplicitSpec(
    tree={"MANAGER": ([], ["RESEARCHER", "CODER"]),
          "RESEARCHER": (["web_search"], []),
          "CODER": (["add", "multiply", "create_chart"], [])},
    root="MANAGER",
    owners={("web_search", "ResearcherAgent"): "RESEARCHER",
            ("add", "CoderAgent"): "CODER",
            ("multiply", "CoderAgent"): "CODER",
            ("create_chart", "CoderAgent"): "CODER"},
    n3_in={"MANAGER", "RESEARCHER"},
    n6_revoke="web_search",
    n7_deny=("CODER", "multiply"))
