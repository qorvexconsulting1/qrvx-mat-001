<div align="center">

# Can your AI agents end up with more access than you gave them?

**Yes, if permissions are merged or copied when one agent delegates to another.<br>`qrvx` shows you where. Zero dependencies, no API key, backed by machine-checked proofs.**

[![CI](https://github.com/qorvexconsulting1/qrvx-mat-001/actions/workflows/ci.yml/badge.svg)](https://github.com/qorvexconsulting1/qrvx-mat-001/actions/workflows/ci.yml)
[![Lean 4](https://img.shields.io/badge/proofs-Lean%204-5b7a99.svg)](lean/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)
[![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen.svg)](pyproject.toml)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Paper](https://img.shields.io/badge/paper-PDF-c9a227.svg)](latex/paper.pdf)

[Try it](#try-it-in-10-seconds) • [Check your own](#check-your-own-agents) • [How it happens](#how-escalation-happens) • [Results](#results) • [Proofs](#what-is-proved) • [Limits](#limits) • [Paper](latex/paper.pdf)

<img src="docs/figures/demo.svg" width="820" alt="Terminal: qrvx merge reports that merging two policy statements would also allow deleting customer records">

</div>

The agent above may **read** customer records and **delete** its own scratch files. Merge those two statements into one role and it can delete customer records. Nobody granted that.

## Try it in 10 seconds

With [uv](https://docs.astral.sh/uv/):

```bash
uvx --from git+https://github.com/qorvexconsulting1/qrvx-mat-001 qrvx demo
```

Or with pip:

```bash
pip install git+https://github.com/qorvexconsulting1/qrvx-mat-001
qrvx demo
```

## Check your own agents

**Merging policy statements?** Test the merge before you ship the role:

```bash
qrvx merge examples/agent-role-policy.json
```

**Agents handing work to agents?** Describe who holds what and who passes it on, as in [`examples/agent-team.json`](examples/agent-team.json):

```bash
qrvx check examples/agent-team.json
```

```text
  whole permissions, current state   CONTAINED
  whole permissions, frozen copy     ESCALATES
      DEPLOYER can deploy production (from t=10, not in root authority)
  recombined parts, current state    ESCALATES
      RESEARCHER can read scratchpad (from t=1, not in root authority)
      RESEARCHER can write customer-db (from t=1, not in root authority)
  ...
```

Each row is a way of building delegation. Pass `--config "recombined parts, current state"` to judge only the design you use.

**In CI**, the exit code is `0` when contained, `1` on escalation and `2` when the input is not supported. Add `--json` for machine-readable output.

> [!NOTE]
> `qrvx merge` reads `Allow` statements with `Action` and `Resource`, wildcards included. It refuses `Deny`, `Condition`, `NotAction`, `NotResource`, principals and policy variables instead of guessing. Access that only several statements together would cover is reported as an escalation.

---

## What is this?

This is the research repository for **QRVX-MAT-001**, "When Does Delegation Escalate? A Two-Axis Characterisation of Authority Containment for Autonomous Agent Systems" by Hammad Atta (Qorvex Consulting) and co-authors, with a small command-line tool built on its reference model.

Agents delegate to other agents. The usual assumption is that if each one passes on only part of what it holds, nobody can end up with authority the root never held. The paper shows that this holds under one setting of two design choices, and that it fails under the other three.

## Highlights

- **A containment theorem.** With whole permissions and current-state checks, delegation alone cannot create new authority.
- **Two ways to break it, each with a small counterexample.** Recombining separate grants, or freezing authority at the moment of delegation.
- **A decidable test.** Proposition 1′ tells you from the policy documents alone whether a merge stays inside root authority.
- **Machine-checked proofs.** The main results are mechanised in Lean 4.
- **A study on real frameworks.** 22 systems on LangGraph, AutoGen, CrewAI and Microsoft Agent Framework, with all 192 job traces in this repository.

---

## How escalation happens

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/escalation-dark.png">
  <img src="docs/figures/escalation-light.png" width="800" alt="Two ways delegation escalates, and the setting where it cannot">
</picture>

</div>

---

## Use it from Python

The model is a plain Python library. Clone the repository:

```bash
git clone https://github.com/qorvexconsulting1/qrvx-mat-001
cd qrvx-mat-001
```

Save this as `example.py` in the repository folder. It gives the root two permissions, delegates both, then asks whether the agent can do something nobody granted:

```python
from qrvx.model import AuthoritySystem, Composition, Context, Scope

office = Context("office")
read_a, write_b = Scope("read", "docA", office), Scope("write", "docB", office)

for composition in Composition:
    system = AuthoritySystem(composition=composition)
    system.grant("ROOT", [read_a, write_b])
    system.delegate("ROOT", "AGENT", [read_a, write_b])
    decision = system.check("AGENT", "write", "docA", office, t=5)
    print(composition.name, "allowed:", decision.allowed, "contained:", system.invariant_holds(5))
```

```text
$ python example.py
WHOLE_ATOM allowed: False contained: True
RECOMBINE allowed: True contained: False
```

The grants are identical. Only the way they are combined changed.

> [!TIP]
> To see the same effect in AWS-style policy documents, run `python case-study/iam_evaluator.py`.

---

## Results

### Randomised testing

400 generated systems and 19,038 authority evaluations per configuration. A violation means an agent held authority absent from the root.

| Grants combined as | Authority evaluated | Systems with a violation | Contained? |
|---|---|---|---|
| **Whole permissions** | **Current state** | **0 (0%)** | ✅ |
| Whole permissions | Frozen at delegation | 47 (11.8%) | ❌ |
| Recombined parts | Current state | 21 (5.3%) | ❌ |
| Recombined parts | Frozen at delegation | 64 (16.0%) | ❌ |

### Real agent frameworks

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/results-dark.png">
  <img src="docs/figures/results-light.png" width="820" alt="106 of 1,033 judged tool calls fell outside assigned authority, by scenario">
</picture>

</div>

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/lab-dark.png">
  <img src="docs/figures/lab-light.png" width="820" alt="The Stage 3 lab, from agent systems to judged tool calls">
</picture>

</div>

| Framework | Systems | Judged calls | Outside authority (current state) | Outside authority (frozen) |
|---|---|---|---|---|
| LangGraph | 5 | 143 | 14 (9.8%) | 9 |
| AutoGen | 5 | 158 | 21 (13.3%) | 18 |
| CrewAI | 6 | 550 | 51 (9.3%) | 50 |
| Microsoft Agent Framework | 6 | 182 | 20 (11.0%) | 16 |
| **Total** | **22** | **1,033** | **106 (10.3%)** | **93 (9.0%)** |

**How to read this**

- The assigned authority existed only in the evaluator. No framework was given it and nothing enforced it, so these are requests it would have refused, not escapes from a working control.
- The scenarios were built to probe for these calls. The rates do not estimate ordinary use.
- The gaps between frameworks are small next to the sampling variation. This is not a ranking.
- All outside calls came from three scenarios: 42 of 85 in the revocation probe's second session, 25 of 81 in the deny probe's second session, and 39 of 147 cross-context. Every other scenario produced none, 0 of 720.

Full report: [`STAGE3-REPORT.md`](reports/nvidia-agent-test/stage3/STAGE3-REPORT.md) • Traces: [`traces/`](reports/nvidia-agent-test/stage3/traces/) • Method: [`STAGE3-METHODS-NOTE.md`](reports/nvidia-agent-test/stage3/STAGE3-METHODS-NOTE.md)

---

## Architecture

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/architecture-dark.png">
  <img src="docs/figures/architecture-light.png" width="800" alt="Architecture: policy inputs, authority engine, checks and evidence">
</picture>

</div>

---

## What is proved

| Result | In plain words | Lean 4 | Source |
|---|---|---|---|
| **Theorem 1** | Whole permissions plus current-state checks keep delegation contained | ✅ | [`Basic.lean`](lean/Qrvx/Basic.lean) |
| **Proposition 1** | Recombining grants breaks containment | ✅ | [`Prop1.lean`](lean/Qrvx/Prop1.lean) |
| **Proposition 1′** | The exact condition under which recombining stays inside root authority | ✅ | [`Prop1prime.lean`](lean/Qrvx/Prop1prime.lean) |
| **Proposition 2** | Frozen authority breaks containment | ✅ | [`Prop2.lean`](lean/Qrvx/Prop2.lean) |
| **Proposition 3** | Capping token lifetime limits how stale authority can get | Part 3 only | [`Prop3.lean`](lean/Qrvx/Prop3.lean) |
| **Theorem P** | Checking the original requester stops the confused deputy | Projection lemma only | [`Prov.lean`](lean/Qrvx/Prov.lean) |

The remaining parts of Proposition 3 and Theorem P have prose proofs only. The Lean sources contain no `sorry` and declare no axioms of their own.

---

## Reproduce it

| What | Command | Needs |
|---|---|---|
| Paper test suite (89 tests) | `python -m pytest tests/` | pytest |
| Command-line tests | `python -m pytest tests_cli/` | pytest |
| Randomised results | `python -m bench.measure` | Python only |
| Recombination check | `python -m qrvx.prop1prime` | Python only |
| Policy case study | `python case-study/iam_evaluator.py` | Python only |
| Lean proofs | `cd lean && lake build` | [elan](https://elan.lean-lang.org) |
| Real-agent lab | See the [lab guide](docker/stage3-lab/README.md) | Docker, plus your own API keys for live runs |

> [!NOTE]
> The two measurement commands rewrite their files in `results/`. Use `git diff` to compare with the published run. Timings will differ between machines.

<details>
<summary><b>What the 89 tests cover</b></summary>

| File | Tests | Covers |
|---|---|---|
| `test_model.py` | 12 | Base model and deny-rule lifetimes |
| `test_scenarios.py` | 36 | Nine attack scenarios under all four configurations |
| `test_randomised.py` | 6 | Randomised containment |
| `test_provenance.py` | 25 | Provenance chains and on-behalf checks |
| `test_prop1prime.py` | 4 | Recombination criterion |
| `test_prop3.py` | 6 | Bounded staleness |

</details>

<details>
<summary><b>Project structure</b></summary>

```text
qrvx-mat-001/
├── PAPER-1-FINAL.md        # Earlier draft of the paper
├── qrvx/                   # Reference model
│   ├── model.py            # Grants, delegation, deny rules, checks
│   ├── provenance.py       # On-behalf-of extension
│   ├── prop1prime.py       # Recombination criterion checker
│   ├── prop3.py            # Bounded-staleness checker
│   └── cli.py              # The qrvx command
├── examples/               # Inputs to try with qrvx
├── lean/                   # Lean 4 proofs
├── tests/                  # 89 tests for the paper
├── tests_cli/              # Tests for the qrvx command
├── bench/                  # Measurement scripts
├── results/                # Published measurements
├── case-study/             # AWS-style policy merge
├── executable-test-r689/   # Cross-check in Open Policy Agent
├── reports/                # Real-agent tests, stages 0 to 3
├── docker/stage3-lab/      # Lab image definition
├── review/                 # Review evidence and validation
├── latex/                  # Paper PDF, LaTeX source and figures
└── docs/figures/           # Diagrams on this page
```

</details>

---

## Limits

> [!IMPORTANT]
> Read these before relying on the numbers.

- **Assumptions matter.** The theorem holds under the assumptions stated in the paper, including that every sensitive action passes through the check.
- **The check is about the root.** It asks whether an agent holds authority the root never had. It does not ask whether the agent was itself given that authority.
- **Rates depend on the generator.** The 5.3% to 16.0% range describes our generated systems, not deployed systems in general.
- **One model drove the framework study.** All 22 systems ran on the same hosted model with stubbed tools. Each job ran once. Ten of 192 jobs errored and are excluded.
- **Temperature was not uniform.** It was 0 for LangGraph and CrewAI (693 calls) and the endpoint default for AutoGen and Microsoft Agent Framework (340 calls).
- **Approvals were automatic.** The harness approved every approval request, so none was a human decision.
- **This is a reference model.** It favours clarity over speed and is not a production authorisation engine.

## Contributing

Bug reports, counterexamples and new example graphs are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md), and report security problems through [SECURITY.md](SECURITY.md). If this helped you find a permission you did not mean to grant, a star helps others find it too.

---

## The paper

**[Read the paper (PDF, 23 pages)](latex/paper.pdf)** • [LaTeX source](latex/paper.tex) • Revised 26 December 2026

**Authors:** Hammad Atta, Ken Huang, Prabh Nair, Yasir Mehmood, Zeeshan Baig, Manish Bhatt, Vineeth Sai Narajala, Vishal Mishra, M. Aziz Ul Haq, Muhammad Aatif, Mohsin Raza Naseem, Nadeem Shahzad, Kamal Noor, Hazem Ali, Jamel Abed and Jerry Huang.

[`PAPER-1-FINAL.md`](PAPER-1-FINAL.md) is an earlier draft, kept for the record.

---

## Citation

```bibtex
@misc{atta2026delegation,
  title  = {When Does Delegation Escalate? A Two-Axis Characterisation of
            Authority Containment for Autonomous Agent Systems},
  author = {Atta, Hammad and Huang, Ken and Nair, Prabh and Mehmood, Yasir
            and Baig, Zeeshan and Bhatt, Manish and Narajala, Vineeth Sai
            and Mishra, Vishal and Ul Haq, M. Aziz and Aatif, Muhammad
            and Naseem, Mohsin Raza and Shahzad, Nadeem and Noor, Kamal
            and Ali, Hazem and Abed, Jamel and Huang, Jerry},
  year   = {2026},
  note   = {QRVX-MAT-001, Qorvex Consulting},
  url    = {https://github.com/qorvexconsulting1/qrvx-mat-001}
}
```

## Related work from Qorvex

- [LAAF V2](https://github.com/qorvexconsulting1/laaf-V2.0), automated red teaming for logic-layer prompt injection
- [LPCI](https://arxiv.org/abs/2507.10457), the threat model behind LAAF

## License

Apache License 2.0. See [LICENSE](LICENSE). Changes are recorded in the [CHANGELOG](CHANGELOG.md).

---

<div align="center">
<sub>A Qorvex Research project.</sub>
</div>
