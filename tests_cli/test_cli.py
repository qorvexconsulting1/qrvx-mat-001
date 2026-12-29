"""Tests for the command line.  Kept apart from tests/, which is the paper's suite."""
import io
import json
import pathlib

import pytest

from qrvx.cli import CONFIGS, DEMO, InputError, _covers, check_spec, main, merge_escalations

ROOT = pathlib.Path(__file__).resolve().parent.parent
SAFE = CONFIGS[0][0]


def allow(action, resource):
    return {"Effect": "Allow", "Action": action, "Resource": resource}


def test_demo_only_the_safe_design_is_contained():
    assert [r["contained"] for r in check_spec(DEMO)] == [True, False, False, False]


def test_frozen_copy_escalates_only_from_revocation():
    frozen = check_spec(DEMO)[1]["escalations"]
    assert {(e["action"], e["resource"], e["first_seen"]) for e in frozen} == {
        ("read", "docA", 5), ("write", "docB", 5)}


def test_recombination_finds_exactly_the_ungranted_pairs():
    spec = json.loads(json.dumps(DEMO))
    del spec["grants"][0]["revoked"]
    report = check_spec(spec)
    assert report[1]["contained"]
    assert {(e["action"], e["resource"]) for e in report[2]["escalations"]} == {
        ("read", "docB"), ("write", "docA")}


def test_deny_rule_removes_the_recombined_scope():
    spec = json.loads(json.dumps(DEMO))
    del spec["grants"][0]["revoked"]
    spec["deny"] = [{"action": "write", "resource": "docA"}, {"action": "read", "resource": "docB"}]
    assert check_spec(spec)[2]["contained"]


def test_delegations_are_applied_in_time_order():
    chain = {"grants": [{"to": "ROOT", "scopes": [["read", "x"]], "revoked": 9}],
             "delegations": [{"from": "A", "to": "B", "at": 2, "scopes": [["read", "x"]]},
                             {"from": "ROOT", "to": "A", "at": 1, "scopes": [["read", "x"]]}]}
    assert {e["agent"] for e in check_spec(chain)[1]["escalations"]} == {"A", "B"}


def test_example_files_and_exit_codes(capsys):
    team = str(ROOT / "examples/agent-team.json")
    assert main(["check", team]) == 1
    assert main(["check", team, "--config", SAFE]) == 0
    assert main(["merge", str(ROOT / "examples/agent-role-policy.json")]) == 1
    assert main(["demo"]) == 0


def test_merge_agrees_with_the_case_study():
    policy = json.loads((ROOT / "case-study/policy_separate.json").read_text())
    _, pairs = merge_escalations(policy)
    assert len(pairs) == 2


@pytest.mark.parametrize("statements, expected", [
    ([allow("s3:Get*", "a/*"), allow("s3:GetObject", "a/b")], []),
    ([allow("x:R", "a"), allow("x:W", "a")], []),
    ([allow("x:R", "a"), allow("x:W", "*")], [("x:R", "*")]),
    ([allow("X:r", "a"), allow("x:R", "b")], []),
])
def test_merge_cases(statements, expected):
    assert merge_escalations({"Statement": statements})[1] == expected


@pytest.mark.parametrize("pattern, target, expected", [
    ("a*", "ab*", True), ("ab*", "a*", False), ("a?", "a*", False),
    ("a?", "ab", True), ("*", "?", True), ("a.c", "abc", False),
])
def test_wildcard_cover_is_never_too_generous(pattern, target, expected):
    assert _covers(pattern, target) is expected


@pytest.mark.parametrize("statement", [
    {"Effect": "Deny", "Action": "a", "Resource": "b"},
    {**allow("a", "b"), "Condition": {}},
    {"Effect": "Allow", "NotAction": "a", "Resource": "b"},
    allow("a", "${aws:username}"),
])
def test_unsupported_policies_are_refused_not_guessed(statement):
    with pytest.raises(InputError):
        merge_escalations({"Statement": [statement]})


@pytest.mark.parametrize("text", [
    "not json", "[]", '{"grants": []}',
    '{"grants": [{"to": "R", "scopes": [["read", "*"]]}], "delegations": []}',
    '{"grants": [{"to": "R", "scopes": [["read", "x"]], "expiry": 4}], "delegations": []}',
])
def test_bad_input_exits_2(text, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    assert main(["check", "-"]) == 2


def test_json_output(capsys):
    main(["check", str(ROOT / "examples/agent-team.json"), "--json"])
    assert [r["contained"] for r in json.loads(capsys.readouterr().out)] == [True, False, False, False]
