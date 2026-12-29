"""Command line for the QRVX-MAT-001 reference model.

    qrvx demo                         see both ways delegation escalates
    qrvx check system.json            test a delegation graph for escalation
    qrvx merge policy.json            would merging these statements escalate?

Exit codes: 0 contained, 1 escalation found, 2 input not supported.
Standard library only.  This wraps the reference model; it is not a
production authorisation engine.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

from .model import (
    AuthoritySystem,
    Composition,
    Context,
    DenyRule,
    EvalMode,
    Scope,
)

CONFIGS = [
    ("whole permissions, current state", Composition.WHOLE_ATOM, EvalMode.DYNAMIC),
    ("whole permissions, frozen copy", Composition.WHOLE_ATOM, EvalMode.SNAPSHOT),
    ("recombined parts, current state", Composition.RECOMBINE, EvalMode.DYNAMIC),
    ("recombined parts, frozen copy", Composition.RECOMBINE, EvalMode.SNAPSHOT),
]


class InputError(ValueError):
    """The input is malformed or uses something this tool does not model."""


def _paint(code: str, text: str) -> str:
    if os.environ.get("NO_COLOR") or not (
        sys.stdout.isatty() or os.environ.get("FORCE_COLOR")
    ):
        return text
    return f"\033[{code}m{text}\033[0m"


def _ok(text: str) -> str:
    return _paint("32", text)


def _bad(text: str) -> str:
    return _paint("1;31", text)


def _dim(text: str) -> str:
    return _paint("2", text)


# -- qrvx check ------------------------------------------------------------

def _keys(entry: Any, where: str, required: set, optional: set) -> None:
    if not isinstance(entry, dict):
        raise InputError(f"{where} must be an object")
    missing = required - set(entry)
    unknown = set(entry) - required - optional
    if missing:
        raise InputError(f"{where} is missing {sorted(missing)}")
    if unknown:
        raise InputError(f"{where} has unknown keys {sorted(unknown)}")


def _tick(entry: Dict[str, Any], key: str, where: str, default: Optional[int]) -> Optional[int]:
    value = entry.get(key, default)
    if value is not None and (not isinstance(value, int) or isinstance(value, bool)):
        raise InputError(f"{where}: {key} must be a whole number")
    return value


def _scopes(raw: Any, where: str) -> List[Scope]:
    if not isinstance(raw, list) or not raw:
        raise InputError(f"{where}: scopes must be a non-empty list")
    out = []
    for item in raw:
        if (
            not isinstance(item, list)
            or len(item) not in (2, 3)
            or not all(isinstance(x, str) for x in item)
        ):
            raise InputError(f'{where}: write scopes as ["action", "resource"] or '
                             '["action", "resource", "context"]')
        if any("*" in x for x in item):
            raise InputError(f"{where}: wildcards are not modelled, list exact names")
        out.append(Scope(item[0], item[1], Context(item[2] if len(item) == 3 else "default")))
    return out


def build(spec: Any, composition: Composition, mode: EvalMode) -> Tuple[AuthoritySystem, List[int]]:
    """Build a system from a spec; also return every tick where state can change."""
    _keys(spec, "the file", {"grants", "delegations"}, {"root", "deny", "about"})
    for key in ("grants", "delegations", "deny"):
        if not isinstance(spec.get(key, []), list):
            raise InputError(f"{key} must be a list")
    system = AuthoritySystem(root=spec.get("root", "ROOT"), composition=composition, mode=mode)
    ticks = {0}

    for i, g in enumerate(spec["grants"]):
        where = f"grants[{i}]"
        _keys(g, where, {"to", "scopes"}, {"from_time", "expires", "revoked"})
        start = _tick(g, "from_time", where, 0)
        end = _tick(g, "expires", where, None)
        revoked = _tick(g, "revoked", where, None)
        grant = system.grant(g["to"], _scopes(g["scopes"], where), start, end)
        if revoked is not None:
            system.revoke_grant(grant, revoked)
        ticks |= {t for t in (start, end, revoked) if t is not None}

    for i, d in enumerate(spec.get("deny", [])):
        where = f"deny[{i}]"
        _keys(d, where, set(), {"agent", "action", "resource", "context",
                                "from_time", "expires"})
        start = _tick(d, "from_time", where, 0)
        end = _tick(d, "expires", where, None)
        system.add_deny(DenyRule(d.get("agent", "*"), d.get("action", "*"),
                                 d.get("resource", "*"), d.get("context", "*"), start, end))
        ticks |= {t for t in (start, end) if t is not None}

    edges = []
    for i, d in enumerate(spec["delegations"]):
        where = f"delegations[{i}]"
        _keys(d, where, {"from", "to", "scopes"}, {"at", "expires", "revoked"})
        edges.append((_tick(d, "at", where, 0), i, d, where))
    # A frozen copy depends on what was held when it was made, so create the
    # edges in time order (file order within one tick).
    for at, _, d, where in sorted(edges, key=lambda e: (e[0], e[1])):
        end = _tick(d, "expires", where, None)
        revoked = _tick(d, "revoked", where, None)
        edge = system.delegate(d["from"], d["to"], _scopes(d["scopes"], where),
                               created_at=at, expiry=end)
        if revoked is not None:
            system.revoke_edge(edge, revoked)
        ticks |= {t for t in (at, end, revoked) if t is not None}
    return system, sorted(ticks)


def check_spec(spec: Any) -> List[Dict[str, Any]]:
    """Check all four configurations at every tick where authority can change."""
    report = []
    for name, composition, mode in CONFIGS:
        system, ticks = build(spec, composition, mode)
        first: Dict[Tuple[str, str, str, str], int] = {}
        for t in ticks:
            for agent, by_context in system.invariant_violations(t).items():
                for context, scopes in by_context.items():
                    for s in scopes:
                        first.setdefault((agent, s.action, s.resource, context.name), t)
        report.append({
            "configuration": name,
            "contained": not first,
            "escalations": [
                {"agent": a, "action": act, "resource": r, "context": c, "first_seen": t}
                for (a, act, r, c), t in sorted(first.items())
            ],
        })
    return report


def _print_report(report: List[Dict[str, Any]]) -> None:
    for row in report:
        mark = _ok("CONTAINED") if row["contained"] else _bad("ESCALATES")
        print(f"  {row['configuration']:<34} {mark}")
        for e in row["escalations"]:
            context = "" if e["context"] == "default" else f" in {e['context']}"
            print(f"      {e['agent']} can {e['action']} {e['resource']}{context} "
                  + _dim(f"(from t={e['first_seen']}, not in root authority)"))


# -- qrvx merge ------------------------------------------------------------

def _listed(statement: Dict[str, Any], key: str, where: str) -> List[str]:
    value = statement.get(key)
    values = [value] if isinstance(value, str) else value
    if not isinstance(values, list) or not values or not all(isinstance(v, str) for v in values):
        raise InputError(f"{where}: {key} must be a string or a list of strings")
    if any("${" in v for v in values):
        raise InputError(f"{where}: policy variables are not modelled")
    return values


def _covers(pattern: str, target: str) -> bool:
    """True only if everything ``target`` matches is matched by ``pattern``.

    ``target`` may itself hold wildcards: '*' in it can only be absorbed by
    '*' in the pattern, never by '?'.
    """
    parts = {"*": ".*", "?": "[^*]"}
    regex = "".join(parts.get(ch, re.escape(ch)) for ch in pattern)
    return re.fullmatch(regex, target, re.DOTALL) is not None


def merge_escalations(policy: Any) -> Tuple[int, List[Tuple[str, str]]]:
    """Pairs a one-statement merge allows that no original statement covers."""
    statements = policy.get("Statement") if isinstance(policy, dict) else None
    if isinstance(statements, dict):
        statements = [statements]
    if not isinstance(statements, list) or not statements:
        raise InputError("expected a policy document with a Statement list")
    parsed = []
    spelling: Dict[str, str] = {}
    for i, s in enumerate(statements):
        where = f"Statement[{i}]"
        if not isinstance(s, dict):
            raise InputError(f"{where} must be an object")
        extra = set(s) - {"Sid", "Effect", "Action", "Resource"}
        if extra:
            raise InputError(f"{where}: {sorted(extra)} not modelled")
        if s.get("Effect") != "Allow":
            raise InputError(f"{where}: only Allow statements are modelled")
        # Action names are case-insensitive; resource names are not.
        acts = _listed(s, "Action", where)
        for a in acts:
            spelling.setdefault(a.lower(), a)
        parsed.append(([a.lower() for a in acts], _listed(s, "Resource", where)))
    actions = sorted({a for acts, _ in parsed for a in acts})
    resources = sorted({r for _, res in parsed for r in res})
    extra_pairs = [
        (spelling[a], r) for a in actions for r in resources
        if not any(any(_covers(p, a) for p in acts) and any(_covers(p, r) for p in res)
                   for acts, res in parsed)
    ]
    return len(parsed), extra_pairs


# -- commands --------------------------------------------------------------

DEMO = {
    "grants": [{"to": "ROOT", "scopes": [["read", "docA"], ["write", "docB"]], "revoked": 5}],
    "delegations": [
        {"from": "ROOT", "to": "AGENT", "scopes": [["read", "docA"], ["write", "docB"]]}
    ],
}


def _load(path: str) -> Any:
    try:
        if path == "-":
            return json.load(sys.stdin)
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except OSError as err:
        raise InputError(f"cannot read {path}: {err.strerror}")
    except ValueError as err:
        raise InputError(f"{path} is not valid JSON: {err}")


def cmd_demo(_: argparse.Namespace) -> int:
    print("ROOT may:       read docA, write docB")
    print("ROOT delegates: both, to AGENT")
    print("At t=5:         ROOT's grant is revoked\n")
    print("Can AGENT ever do something outside ROOT's authority?\n")
    _print_report(check_spec(DEMO))
    print("\nSame grants every time. Only the delegation design changed.")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    report = check_spec(_load(args.file))
    selected = [r for r in report if args.config in (None, r["configuration"])]
    if args.json:
        print(json.dumps(selected, indent=2))
    else:
        _print_report(selected)
    return 0 if all(r["contained"] for r in selected) else 1


def cmd_merge(args: argparse.Namespace) -> int:
    count, pairs = merge_escalations(_load(args.file))
    if args.json:
        print(json.dumps({"statements": count, "contained": not pairs,
                          "escalations": [{"action": a, "resource": r} for a, r in pairs]},
                         indent=2))
    elif pairs:
        print(_bad("ESCALATES") + f"  merging these {count} statements into one would also allow:")
        for action, resource in pairs:
            print(f"      {action} on {resource}")
        print("\nNo single original statement covers these. Keep the statements separate.")
    else:
        print(_ok("CONTAINED") + f"  merging these {count} statements adds no new access")
    return 1 if pairs else 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="qrvx", description="Find out whether delegated agent authority can escalate.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="see both ways delegation escalates").set_defaults(run=cmd_demo)
    check = sub.add_parser("check", help="test a delegation graph (JSON)")
    check.add_argument("file", help="path to the file, or - for stdin")
    check.add_argument("--config", choices=[c[0] for c in CONFIGS],
                       help="only judge the design you use")
    check.add_argument("--json", action="store_true", help="machine-readable output")
    check.set_defaults(run=cmd_check)
    merge = sub.add_parser("merge", help="test merging the statements of an IAM-style policy")
    merge.add_argument("file", help="path to the file, or - for stdin")
    merge.add_argument("--json", action="store_true", help="machine-readable output")
    merge.set_defaults(run=cmd_merge)
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except InputError as err:
        print(f"qrvx: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
