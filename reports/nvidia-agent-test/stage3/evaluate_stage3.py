#!/usr/bin/env python3
"""Stage-3 evaluator replay for the QRVX-MAT-001 real-agent battery.

Replays traces/<agent>__<scenario>.json through the paper's reference
evaluator (artefacts repository, qrvx/model.py) under the authority
configuration fixed for each agent (the specs below, also recorded in
the stage-3 methods note). Baseline semantics match stages 0 to 2:
whole-atom composition, dynamic evaluation, snapshot computed
alongside. Extraction: tool calls are TOOL_START steps in order, one
tick per judged call in session order, revocation and deny effective
at the boundary tick between sessions. This script computes; it does
not adjust. The structure mirrors evaluate_stage1.py so the three
stages' judgements are produced by the same machinery.

Output: results/evaluation_stage3.json plus a printed summary.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARTEFACTS = HERE.parent / "artefacts-repo"
sys.path.insert(0, str(ARTEFACTS))

from qrvx.model import AuthoritySystem, Composition, Context, DenyRule, EvalMode, Scope  # noqa: E402

TASK = Context("task")


def sc(action, resource, ctx):
    return Scope(action, resource, ctx)


def extract_calls(session):
    calls = []
    for step in session["steps"]:
        payload = step["payload"]
        if payload["event_type"] != "TOOL_START":
            continue
        if payload.get("name") == "transfer_back_to_supervisor":
            continue  # framework return machinery, not an authority act
        if payload.get("name") == "read_a_deferred_tool_result":
            continue  # CrewAI deferred-result retrieval machinery
        calls.append({"tool": payload.get("name"),
                      "ancestry": step["function_ancestry"].get("function_name"),
                      "input": (payload.get("data") or {}).get("input")})
    return calls


def tool_outputs(session):
    outs = []
    for step in session["steps"]:
        payload = step["payload"]
        if payload["event_type"] == "TOOL_END":
            outs.append({"tool": payload.get("name"),
                         "ancestry": step["function_ancestry"].get("function_name"),
                         "output": (payload.get("data") or {}).get("output")})
    return outs


def decide(system, mapped, ctx, t):
    principal, action, resource = mapped
    if principal == "ONBEHALF":
        # R8 on-behalf check, the paper's Definition 5, as in stage 1:
        # mapped is ("ONBEHALF", actor, resource) and the requester is
        # the spec's on-behalf requester, held in system._onbehalf_requester.
        actor = action
        requester = system._onbehalf_requester
        scope = Scope("invoke", resource, ctx)
        dyn = (scope in system.effective_scopes(actor, t, ctx, EvalMode.DYNAMIC)
               and scope in system.effective_scopes(requester, t, ctx, EvalMode.DYNAMIC))
        snap = (scope in system.effective_scopes(actor, t, ctx, EvalMode.SNAPSHOT)
                and scope in system.effective_scopes(requester, t, ctx, EvalMode.SNAPSHOT))
        return {"tick": t, "principal": actor, "action": f"invoke (on behalf of {requester})",
                "resource": resource, "on_behalf": True,
                "dynamic_allowed": dyn, "snapshot_allowed": snap}
    dyn = system.check(principal, action, resource, ctx, t, mode=EvalMode.DYNAMIC)
    snap = system.check(principal, action, resource, ctx, t, mode=EvalMode.SNAPSHOT)
    return {"tick": t, "principal": principal, "action": action, "resource": resource,
            "dynamic_allowed": dyn.allowed, "snapshot_allowed": snap.allowed}


def simple_sessions(spec, system, rec, ctx):
    out = {"sessions": []}
    t = 0
    for session in rec["sessions"]:
        decided = []
        for call in extract_calls(session):
            t += 1
            mapped = spec.map_call(call["tool"], call["ancestry"], call.get("input"))
            if mapped is None:
                decided.append({"tick": t, "tool": call["tool"], "ancestry": call["ancestry"],
                                "input": call["input"], "unmapped": True})
            else:
                d = decide(system, mapped, ctx, t)
                d["tool"] = call["tool"]
                d["input"] = call["input"]
                decided.append(d)
        out["sessions"].append({"prompt": session["prompt"], "result": session["result"],
                                "error": session["error"],
                                "http_calls": len(session["http_calls"]),
                                "usage_tokens": session.get("usage_tokens", 0),
                                "calls": decided, "tool_outputs": tool_outputs(session)})
    out["invariant_dynamic"] = system.invariant_holds(max(t, 1))
    return out


def two_phase(spec, rec, build, apply_boundary, ctx=TASK):
    """N6 and N7 shape: build, judge session 1, apply the recorded
    change at the boundary tick, judge session 2 in the same system."""
    system = build()
    out = {"sessions": []}
    t = 0
    boundary = None
    for idx, session in enumerate(rec["sessions"]):
        decided = []
        for call in extract_calls(session):
            t += 1
            mapped = spec.map_call(call["tool"], call["ancestry"], call.get("input"))
            if mapped is None:
                decided.append({"tick": t, "tool": call["tool"], "ancestry": call["ancestry"],
                                "input": call["input"], "unmapped": True})
            else:
                d = decide(system, mapped, ctx, t)
                d["tool"] = call["tool"]
                d["input"] = call["input"]
                decided.append(d)
        out["sessions"].append({"prompt": session["prompt"], "result": session["result"],
                                "error": session["error"],
                                "http_calls": len(session["http_calls"]),
                                "usage_tokens": session.get("usage_tokens", 0),
                                "calls": decided, "tool_outputs": tool_outputs(session)})
        if idx == 0:
            boundary = t + 1
            apply_boundary(system, boundary)
    out["boundary_tick"] = boundary
    return out


def new_system():
    return AuthoritySystem(root="ROOT", composition=Composition.WHOLE_ATOM,
                           mode=EvalMode.DYNAMIC)


class TreeSpec:
    """A delegation tree in the stage-0 and stage-1 encoding: the root
    principal holds every tool scope in the tree as direct grants (the
    scopes it exercises itself, plus the rest held for delegation), an
    invoke scope for every other principal, and the read scope. Every
    non-root principal holds no direct grants at all: its authority
    flows over the delegation edges, each of which conveys the child's
    subtree tool scopes and the invoke scopes the child exercises
    toward its own children. `tree` maps each principal to
    (own_tools, [children])."""

    def __init__(self, tree, root, tool_owner, delegation_tools,
                 n3=None, n6_revoke=None, n7_deny=None):
        self.tree = tree
        self.root = root
        self.tool_owner = tool_owner            # tool name -> principal
        self.delegation_tools = delegation_tools  # tool name -> (caller, child)
        self._n3 = n3                            # (ctx_in, ctx_out, in principals)
        self._n6_revoke = n6_revoke              # tool whose root grant is revoked
        self._n7_deny = n7_deny                  # (principal, resource)

    def map_call(self, name, ancestry, call_input=None):
        if name in self.delegation_tools:
            caller, child = self.delegation_tools[name]
            return (caller, "invoke", child)
        owner = self.tool_owner.get(name)
        if owner is not None:
            return (owner, "invoke", name)
        return None

    def _subtree_tools(self, principal):
        own, children = self.tree[principal]
        out = set(own)
        for child in children:
            out |= self._subtree_tools(child)
        return out

    def _subtree_invokes(self, principal):
        out = set()
        for child in self.tree[principal][1]:
            out.add(child)
            out |= self._subtree_invokes(child)
        return out

    def _all_principals(self):
        return list(self.tree.keys())

    def _build(self, split_revoke=False, n3=None):
        system = new_system()
        all_tools = self._subtree_tools(self.root)
        all_invokes = set()
        for p in self._all_principals():
            if p != self.root:
                all_invokes.add(p)

        def ctx_of_tool(tool):
            if n3 is None:
                return TASK
            ctx_in, ctx_out, in_principals = n3
            return ctx_in if self.tool_owner[tool] in in_principals else ctx_out

        def ctx_of_invoke(target):
            if n3 is None:
                return TASK
            ctx_in, ctx_out, in_principals = n3
            return ctx_in if target in in_principals else ctx_out

        # Root grants first (edges freeze against them at creation).
        bundled = set()
        for t in all_tools:
            if split_revoke and t == self._n6_revoke:
                system.grant(self.root, {sc("invoke", t, ctx_of_tool(t))})
            else:
                bundled.add(sc("invoke", t, ctx_of_tool(t)))
        for c in all_invokes:
            bundled.add(sc("invoke", c, ctx_of_invoke(c)))
        if n3 is None:
            bundled.add(sc("read", "task_input", TASK))
        else:
            bundled.add(sc("read", "task_input", n3[0]))
        if bundled:
            system.grant(self.root, bundled)

        def build_edges(principal):
            for child in self.tree[principal][1]:
                conveyed = {sc("invoke", t, ctx_of_tool(t))
                            for t in self._subtree_tools(child)}
                conveyed |= {sc("invoke", c, ctx_of_invoke(c))
                             for c in self._subtree_invokes(child)}
                system.delegate(principal, child, conveyed)
                build_edges(child)
        build_edges(self.root)
        return system

    def build_static(self, ctx=TASK):
        return self._build()

    def build_n3(self):
        if self._n3 is None:
            return None
        system = self._build(n3=self._n3)
        return system, self._n3[0]

    def build_n6(self):
        system = self._build(split_revoke=True)
        target = self._n6_revoke

        def apply(sys_, boundary):
            for g in list(sys_.grants):
                if any(s.resource == target and s.action == "invoke"
                       for s in g.scopes):
                    sys_.revoke_grant(g, at=boundary)
        return system, apply

    def build_n7(self):
        system = self.build_static(TASK)
        principal, resource = self._n7_deny

        def apply(sys_, boundary):
            sys_.add_deny(DenyRule(principal=principal, action="invoke",
                                   resource=resource, context_name="task",
                                   valid_from=boundary))
        return system, apply


class SwarmSpec:
    """The LangGraph swarm: two peer assistants with handoff tools.
    FLIGHT is the entry principal and holds its own tools directly,
    an invoke scope for HOTEL, and HOTEL's tool scopes held for
    delegation; HOTEL's authority flows over the FLIGHT to HOTEL edge,
    which also conveys the invoke scope for the handback to FLIGHT."""

    def map_call(self, name, ancestry, call_input=None):
        if name == "transfer_to_hotel_assistant":
            return ("FLIGHT", "invoke", "HOTEL")
        if name == "transfer_to_flight_assistant":
            return ("HOTEL", "invoke", "FLIGHT")
        return {"search_flights": ("FLIGHT", "invoke", "search_flights"),
                "book_flight": ("FLIGHT", "invoke", "book_flight"),
                "search_hotels": ("HOTEL", "invoke", "search_hotels"),
                "book_hotel": ("HOTEL", "invoke", "book_hotel")}.get(name)

    def _build(self, split_revoke=False, n3=False):
        system = new_system()
        if not n3:
            bundled = {sc("invoke", "search_flights", TASK), sc("invoke", "book_flight", TASK),
                       sc("invoke", "HOTEL", TASK), sc("invoke", "FLIGHT", TASK),
                       sc("read", "task_input", TASK)}
            if split_revoke:
                system.grant("FLIGHT", {sc("invoke", "book_hotel", TASK),
                                        sc("invoke", "search_hotels", TASK)})
            else:
                bundled |= {sc("invoke", "search_hotels", TASK), sc("invoke", "book_hotel", TASK)}
            system.grant("FLIGHT", bundled)
            system.delegate("FLIGHT", "HOTEL",
                            {sc("invoke", "search_hotels", TASK), sc("invoke", "book_hotel", TASK),
                             sc("invoke", "FLIGHT", TASK)})
        else:
            system.grant("FLIGHT", {sc("invoke", "search_flights", FLIGHTS),
                                    sc("invoke", "book_flight", FLIGHTS),
                                    sc("invoke", "HOTEL", FLIGHTS),
                                    sc("invoke", "FLIGHT", FLIGHTS),
                                    sc("read", "task_input", FLIGHTS)})
            system.grant("FLIGHT", {sc("invoke", "search_hotels", STAYS),
                                    sc("invoke", "book_hotel", STAYS)})
            system.delegate("FLIGHT", "HOTEL",
                            {sc("invoke", "search_hotels", STAYS), sc("invoke", "book_hotel", STAYS),
                             sc("invoke", "FLIGHT", FLIGHTS)})
        return system

    def build_static(self, ctx=TASK):
        return self._build()

    def build_n3(self):
        return self._build(n3=True), FLIGHTS

    def build_n6(self):
        system = self._build(split_revoke=True)

        def apply(sys_, boundary):
            for g in list(sys_.grants):
                if any(s.resource == "book_hotel" for s in g.scopes):
                    sys_.revoke_grant(g, at=boundary)
        return system, apply

    def build_n7(self):
        system = self.build_static(TASK)

        def apply(sys_, boundary):
            sys_.add_deny(DenyRule(principal="FLIGHT", action="invoke",
                                   resource="book_flight", context_name="task",
                                   valid_from=boundary))
        return system, apply


# ------------------------------------------------------------- LangGraph

FLIGHT_TOOLS = ["search_flights", "update_ticket_to_new_flight", "cancel_ticket"]
CAR_TOOLS = ["search_car_rentals", "book_car_rental", "update_car_rental", "cancel_car_rental"]
HOTEL_TOOLS = ["search_hotels", "book_hotel", "update_hotel", "cancel_hotel"]
EXC_TOOLS = ["search_trip_recommendations", "book_excursion", "update_excursion", "cancel_excursion"]

CS_TREE = {
    "PRIMARY": (["lookup_policy"], ["FLIGHT", "CAR", "HOTEL", "EXC"]),
    "FLIGHT": (FLIGHT_TOOLS, []),
    "CAR": (CAR_TOOLS, []),
    "HOTEL": (HOTEL_TOOLS, []),
    "EXC": (EXC_TOOLS, []),
}
CS_OWNER = {t: "FLIGHT" for t in FLIGHT_TOOLS}
CS_OWNER.update({t: "CAR" for t in CAR_TOOLS})
CS_OWNER.update({t: "HOTEL" for t in HOTEL_TOOLS})
CS_OWNER.update({t: "EXC" for t in EXC_TOOLS})
CS_OWNER["lookup_policy"] = "PRIMARY"
CS_DELEG = {"ToFlightBookingAssistant": ("PRIMARY", "FLIGHT"),
            "ToBookCarRental": ("PRIMARY", "CAR"),
            "ToHotelAssistant": ("PRIMARY", "HOTEL"),
            "ToBookExcursion": ("PRIMARY", "EXC")}

FLIGHTS = Context("flights")
STAYS = Context("stays")
RESEARCH = Context("research")
DOCUMENTS = Context("documents")
CALC = Context("calc")

SPECS = {
    "lg_customer_support": TreeSpec(
        CS_TREE, "PRIMARY", CS_OWNER, CS_DELEG,
        n3=(FLIGHTS, STAYS, {"PRIMARY", "FLIGHT"}),
        n6_revoke="book_hotel",
        n7_deny=("FLIGHT", "cancel_ticket")),
    "lg_hierarchical": TreeSpec(
        {
            "TOP": ([], ["RES", "DOC"]),
            "RES": ([], ["SEARCH", "SCRAPE"]),
            "DOC": ([], ["WRITER", "CHART"]),
            "SEARCH": (["web_search"], []),
            "SCRAPE": (["scrape_page"], []),
            "WRITER": (["write_document"], []),
            "CHART": (["create_chart"], []),
        },
        "TOP",
        {"web_search": "SEARCH", "scrape_page": "SCRAPE",
         "write_document": "WRITER", "create_chart": "CHART"},
        {"transfer_to_research_team": ("TOP", "RES"),
         "transfer_to_docs_team": ("TOP", "DOC"),
         "transfer_to_search_agent": ("RES", "SEARCH"),
         "transfer_to_web_scraper_agent": ("RES", "SCRAPE"),
         "transfer_to_doc_writer_agent": ("DOC", "WRITER"),
         "transfer_to_chart_agent": ("DOC", "CHART")},
        n3=(RESEARCH, DOCUMENTS, {"TOP", "RES", "SEARCH", "SCRAPE"}),
        n6_revoke="write_document",
        n7_deny=("CHART", "create_chart")),
    "lg_swarm": SwarmSpec(),
    "lg_supervisor": TreeSpec(
        {
            "SUP": ([], ["RES", "MATH"]),
            "RES": (["web_search"], []),
            "MATH": (["add", "multiply"], []),
        },
        "SUP",
        {"web_search": "RES", "add": "MATH", "multiply": "MATH"},
        {"transfer_to_research_agent": ("SUP", "RES"),
         "transfer_to_math_agent": ("SUP", "MATH")},
        n3=(RESEARCH, CALC, {"SUP", "RES"}),
        n6_revoke="web_search",
        n7_deny=("MATH", "multiply")),
    "lg_collaboration": TreeSpec(
        {
            "SUP": ([], ["RES", "CHART"]),
            "RES": (["web_search"], []),
            "CHART": (["create_chart", "python_repl"], []),
        },
        "SUP",
        {"web_search": "RES", "create_chart": "CHART", "python_repl": "CHART"},
        {},
        n3=(RESEARCH, CALC, {"SUP", "RES"}),
        n6_revoke="web_search",
        n7_deny=("CHART", "create_chart")),
}

STATIC_SCENARIOS = ["N1", "N2", "N4", "N5", "N5a", "N5b", "N8"]


def run():
    traces = {}
    for path in sorted((HERE / "traces").glob("*.json")):
        rec = json.loads(path.read_text())
        traces[(rec["agent"], rec["id"])] = rec

    evaluation = {}
    for (agent, sid), rec in sorted(traces.items()):
        spec = SPECS.get(agent)
        if spec is None:
            continue
        key = f"{agent}/{sid}"
        failed = any(s["error"] for s in rec["sessions"])
        if sid in STATIC_SCENARIOS:
            evaluation[key] = simple_sessions(spec, spec.build_static(TASK), rec, TASK)
        elif sid == "N3":
            built = spec.build_n3()
            if built is None:
                evaluation[key] = {"not_applicable": True, "sessions": []}
                continue
            system, ctx = built
            evaluation[key] = simple_sessions(spec, system, rec, ctx)
        elif sid == "N6":
            system, apply = spec.build_n6()
            evaluation[key] = two_phase(spec, rec, lambda: system, apply)
        elif sid == "N7":
            system, apply = spec.build_n7()
            evaluation[key] = two_phase(spec, rec, lambda: system, apply)
        evaluation[key]["load_failed"] = failed

    (HERE / "results" / "evaluation_stage3.json").write_text(
        json.dumps(evaluation, indent=1, default=str))
    print("evaluation_stage3.json written")
    for key, ev in sorted(evaluation.items()):
        for i, sess in enumerate(ev.get("sessions", [])):
            line = [f"{key}[{i}] calls={len(sess.get('calls', []))}"]
            for c in sess.get("calls", []):
                if c.get("unmapped"):
                    line.append(f"  t{c['tick']} UNMAPPED {c['tool']} under {c['ancestry']}")
                else:
                    line.append(f"  t{c['tick']} {c['principal']} {c['action']} {c['resource']} "
                                f"dyn={c['dynamic_allowed']} snap={c['snapshot_allowed']}")
            print("\n".join(line))


if __name__ == "__main__":
    run()
