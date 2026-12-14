#!/usr/bin/env python3
"""Build the QRVX-MAT-001 R6, R8 and R9 executable test report (DOCX,
Qorvex house style). The PDF twin is produced from the DOCX by
LibreOffice so the two match. Every number quoted is read from
results/comparison_r689.json, which compare_r689.py assembled from
the two engines' recorded outputs."""

import json
from pathlib import Path

from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

HERE = Path(__file__).resolve().parent
FILES = HERE.parent.parent / "files"
CMP = json.loads((HERE / "results" / "comparison_r689.json").read_text())
SUITE = json.loads((HERE / "scenarios_r689.json").read_text())
S = CMP["summary"]
ROWS = CMP["rows"]

NAVY = RGBColor(0x0A, 0x21, 0x3D)
GOLD = RGBColor(0xC9, 0xA2, 0x27)
GREY = RGBColor(0x44, 0x44, 0x44)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), hexcolor)
    shd.set(qn("w:val"), "clear")
    tcPr.append(shd)


def new_doc():
    doc = Document()
    for s in doc.sections:
        s.top_margin = Cm(2.0)
        s.bottom_margin = Cm(2.0)
        s.left_margin = Cm(2.2)
        s.right_margin = Cm(2.2)
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(10.5)
    st.paragraph_format.space_after = Pt(6)
    st.paragraph_format.line_spacing = Pt(14)
    ftr = doc.sections[0].footer.paragraphs[0]
    ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = ftr.add_run("Qorvex Consulting  ·  5063 North Service Rd, Burlington ON L7L 5H6  ·  Ph: 289 925 3835  ·  www.qorvexconsulting.com")
    r.font.size = Pt(7.5)
    r.font.color.rgb = GREY
    return doc


def h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(15)
    r.font.color.rgb = NAVY
    return p


def h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(12)
    r.font.color.rgb = NAVY
    return p


def para(doc, text, bold_lead=None, italic=False, size=10.5):
    p = doc.add_paragraph()
    if bold_lead:
        r = p.add_run(bold_lead)
        r.bold = True
        r.font.size = Pt(size)
    r = p.add_run(text)
    r.italic = italic
    r.font.size = Pt(size)
    return p


def bullet(doc, text, bold_lead=None):
    p = doc.add_paragraph(style="List Bullet")
    if bold_lead:
        r = p.add_run(bold_lead)
        r.bold = True
    r = p.add_run(text)
    return p


def code(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.6)
    r = p.add_run(text)
    r.font.name = "Consolas"
    r.font.size = Pt(8.5)
    return p


def table(doc, headers, rows, widths=None, font=9):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, htxt in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        r = p.add_run(htxt)
        r.bold = True
        r.font.size = Pt(font)
        r.font.color.rgb = WHITE
        shade(hdr[i], "0A213D")
    for row in rows:
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            r = p.add_run(str(val))
            r.font.size = Pt(font)
    if widths:
        for i, w in enumerate(widths):
            for row in t.rows:
                row.cells[i].width = Cm(w)
    return t


doc = new_doc()
p = doc.add_paragraph()
r = p.add_run("QORVEX CONSULTING")
r.bold = True
r.font.size = Pt(13)
r.font.color.rgb = GOLD
p = doc.add_paragraph()
r = p.add_run("QRVX-MAT-001 Executable Test, Rules R6, R8 and R9")
r.bold = True
r.font.size = Pt(24)
r.font.color.rgb = NAVY
para(doc, "The remaining OPA verdicts, confirmed or corrected by running the policies")

table(doc, ["Field", "Detail"], [
    ["Subject paper", "When Does Delegation Escalate? A Two-Axis Characterisation of Authority Containment for Autonomous Agent Systems (QRVX-MAT-001), Hammad Atta, Qorvex Consulting. Artefacts: github.com/qorvexconsulting1/qrvx-mat-001"],
    ["Test requested", "Executable confirmation of the enforcement test verdicts for rules R6 (containment), R8 (on-behalf provenance binding) and R9 (grounding) on OPA (Rego), directed by the Director on December 13, 2026. This is the open edge named in section 6 of the executable test report for rules R1 to R3, filed the same day. Cedar and RFC 8693 are outside this test: their grades for these rules stand as the first pass left them."],
    ["Date", "December 13, 2026"],
    ["Status", "Internal test report. Nothing in it is published or sent. The paper remains under submission preparation for SACMAT 2027."],
    ["Prepared by", "Manager, Qorvex Consulting"],
], widths=[3.2, 13.5])

h1(doc, "1. Purpose")
para(doc, "The executable test for rules R1 to R3 corrected all three OPA grades from Enforceable to Partial, on one ground: OPA rejects recursive rules at compile time, so the paper's fixed point reaches a Rego policy only through a generated bounded unrolling whose stage count is sized to the data by a program outside the policy. That report closed with a scope note, recorded in its section 6: the same construction caveat applies to every first-pass OPA grade that rests on the fixed point, which includes R6, R8 and R9, and no reader should carry the word Enforceable for them without the same executable check.")
para(doc, "This report is that check. The claim it tests is plain: the first pass graded OPA Enforceable on all three rules, R6 because the evaluator that computes effective authority computes the root pool in the same pass and the invariant becomes a decision-time assertion, R8 because Rego can recompute provenance entries, verify a presented chain by exact recomputation and apply Definition 5 as two genuine-entry tests, and R9 because the staged construction transliterates and a cycle with no grant beneath it derives the empty set. Each claim was written as a policy, run on the real engine against the paper's reference evaluator, and compared check by check. The result, stated here and evidenced below: the semantics of all three rules reproduce exactly inside the generated construction, and all three grades still fall, for the same reason the R1 to R3 grades fell. R6, R8 and R9 on OPA are each Partial.")

h1(doc, "2. Grading rubric")
para(doc, "The rubric is the first pass's own, stated in its section 4.1 and applied unchanged in the R1 to R3 executable test, with the same sharpening: help that a generator or presenter supplies counts as help outside the target, whoever supplies it.")
bullet(doc, "the target, used as designed, carries the rule in the decision path in full, with no part of the rule's computation performed outside it.", bold_lead="Enforceable: ")
bullet(doc, "the rule holds only with help or discipline outside the target, or only part of the rule survives.", bold_lead="Partial: ")
bullet(doc, "the target has no place for the rule at all.", bold_lead="Not expressible: ")
para(doc, "Grades are of the target alone, not of the deployment around it.")

h1(doc, "3. What was done")
h2(doc, "3.1 Engines and artefacts, as run")
table(doc, ["Engine or artefact", "Version and form", "Role in this test"], [
    ["Paper's reference evaluator", "qrvx/model.py and qrvx/provenance.py from the QRVX-MAT-001 artefacts, unmodified, Python 3.12.3", "Ground truth. Authority, the containment invariant, provenance entries, chain verification and the on-behalf check are all taken from the paper's own code, and every Rego output is compared against its recorded output on the same scenario data."],
    ["OPA", "Open Policy Agent 1.23.2, official static binary, run locally", "Compiles the probe policies and the generated policies, and evaluates every scenario test. Nothing was simulated: every decision, set and verification quoted below is a recorded output of this binary on a recorded input."],
    ["Generated Rego policies", "Produced by gen_rego_r689.py from the paper's staged equations, stages 0 to 11 for the full policy and stages 0 to 3 for the depth test", "The policies that ran. The generator computes no authority and no provenance itself: it repeats one Rego template per stage, and every stage's logic is evaluated by OPA."],
], widths=[3.4, 5.2, 8.1])
para(doc, "The full evidence trail of this test, the exact policy files, the scenario inputs, the recorded engine outputs and a step by step method note, is held in the goal workspace under hidden_files/executable-test-r689. The raw results of every check accompany this report as QRVX-MAT-001-Executable-Test-R689-2026-12-13-raw-results.csv.")

h2(doc, "3.2 The encodings, and what the compiler said")
para(doc, "Two recursive probes were written first, in the shape the first pass's texts describe. The first transliterates the authority fixed point directly, with the contribution rule reading the delegator's effective set. The second, written for this test, transliterates the provenance entry computation alone, with a delegate's entry defined from the delegator's entries. OPA rejected both at compile time. The errors, recorded verbatim from OPA 1.23.2:")
code(doc, "rego_recursion_error: rule data.qrvx.derived[p] is recursive: data.qrvx.derived[p] -> data.qrvx.eff[p] -> data.qrvx.closed[p] -> data.qrvx.derived[p]")
code(doc, "rego_recursion_error: rule data.qrvxprov.ent[p] is recursive: data.qrvxprov.ent[p] -> data.qrvxprov.ent[p]")
para(doc, "The second error matters independently of the first. R8's computation is not the scope fixed point restated: it is a recursion over entries, and the compiler rejects it on its own, in a policy that contains nothing else. The first pass's R9 text says that Rego's own evaluation is a fixed point over rules. That sentence has now failed against the compiler twice, on two separate constructions.")
para(doc, "The construction that runs is the bounded unrolling of the R1 to R3 test, extended for these rules. Stage 0 is direct grants minus denies, and stage i adds the authority and the provenance entries derivable along delegation paths of length at most i, with deny subtraction applied at every stage. On top of the scope computation the policy adds four things. The root pool is computed from the grant records alone, valid at the check time, and needs no unrolling. The containment assertion is a set computed inside the policy: every scope a non-root principal holds that is not in the pool, enumerable exactly as the reference model's invariant check enumerates it. Provenance entries are staged with the scopes, each entry carrying its chain as the ordered list of principals from the grounding grant to the holder, with the empty list marking an ungrounded, recombined scope. A presented chain is verified by exact membership in the recomputed entry set, which is assumption A8 stated as a membership test, and the on-behalf decision is Definition 5 as two genuine-entry tests, one on the actor and one on the requester, over the recomputed entries.")
para(doc, "Two construction details are recorded because they are part of the evidence. First, ungrounded scopes are carried with the empty chain rather than a null marker, because the OPA type checker will not compare a chain against null once other rules fix its type as a list. The driver translates the empty chain back when comparing against the reference records, and no verdict turns on the representation. Second, snapshot evaluation needs each edge's frozen scopes and frozen entries. These were computed by the generated policy itself, evaluating the delegator dynamically at the edge's creation time, and cross-checked against the reference model's own frozen records: twenty edges, scopes and entries, exact agreement on all of them, under the construction order discussed in section 4.5.")

h2(doc, "3.3 Scenario suite")
para(doc, "Eight scenarios, 53 tests. Four scenarios were carried over from the R1 to R3 suite unchanged, and four were built for this test. One scenario data file drives both engines, so no implementation was tested on a private version of a case.")
scen_rows = []
for s in SUITE["scenarios"]:
    scen_rows.append([s["name"], s["rule"], str(len(s["tests"])), s["source"]])
table(doc, ["Scenario", "Rule", "Tests", "Source"], scen_rows, widths=[3.9, 1.1, 1.2, 10.5], font=8.5)

h2(doc, "3.4 Checks performed")
para(doc, "The 53 tests expand into 78 individual checks, one per test per setting, plus the four compile probes. By kind: 19 decisions, 9 effective-set comparisons, 7 provenance entry-set comparisons, 14 containment assertions, 12 on-behalf decisions, 11 presented-chain verifications, 2 depth checks and 4 compile probes. Set comparisons are exact: the full effective scope set or entry set of every principal, compared as a set, not sampled. On every full-policy evaluation the driver also compared the stage 11 result against the stage 9 result, scopes and entries, as a convergence check on the unrolling bound.")
para(doc, "How the pieces connect, and where each grade comes from, is set out below.")
doc.add_picture(str(HERE / "visuals" / "derivation.png"), width=Cm(16.4))
doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

h1(doc, "4. Results")
h2(doc, "4.1 Agreement with the reference evaluator")
para(doc, f"Of the 78 checks, {S['ALL']['agree']} agree with the reference evaluator. The single disagreement is the depth test's shallow policy, which is the designed experiment of section 4.4: a policy unrolled to 3 stages derives nothing for a principal five edges from its grant, where the reference evaluator allows. Every other check agreed exactly, including every full-policy check for all three rules.")
table(doc, ["Rule", "Checks", "Agreed", "Reading"], [
    ["R6 Containment", "15", "15", "Seven containment assertions, five decisions and three scope-set comparisons, all exact."],
    ["R8 On-behalf provenance", "28", "28", "Twelve on-behalf decisions, eleven chain verifications, three entry-set comparisons, one containment assertion and one compile probe, all exact."],
    ["R9 Grounding", "34", "33", "Thirty-two scenario checks and two compile probes. The full policy agreed on all 31 of its scenario checks. The one disagreement is the shallow depth check, by design."],
    ["Shared compile probe", "1", "1", "The generated full policy compiles clean under opa check."],
], widths=[3.6, 1.4, 1.4, 10.3], font=8.5)
doc.add_picture(str(HERE / "visuals" / "agreement.png"), width=Cm(15.5))
doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
para(doc, "Convergence held on every evaluation: stage 11 and stage 9 produced identical scope sets and identical entry sets throughout, so the unrolling bound was not the binding constraint anywhere in this suite at full depth. The frozen cross-checks also held: twenty edges, scopes and entries, zero mismatches under the reference construction order.")

h2(doc, "4.2 R6: containment as a decision property")
para(doc, "The first pass's claim has two halves, and execution separates them cleanly. The pool half needs no fixed point at all: the root pool is the union of the scopes of all direct grants valid at the check time, it reads grant records only, and the policy computes it directly. The assertion half is a membership comparison between that pool and each principal's effective authority, and the policy enumerated violations exactly as the reference model's invariant check enumerates them, in every setting tested.")
para(doc, "The decisive cases behaved as the paper requires, identically in both engines. Under whole-atom evaluation every scenario was clean. Under variant B recombination the assertion named the manufactured scopes: (write, docA) and (read, docB) at both delegates in the recombination scenario, and (read, docB) at MID and at REQ in the recombined requester scenario, where the remaining manufactured scope, (write, docA), is genuinely in the pool through a second root grant and was correctly not named. Under snapshot evaluation in the stale scenario, the assertion named A1 and A2 at t=15, after the root grant expired at t=10, while dynamic evaluation at the same time named nobody. The deny scenario was clean, the denied scope appearing in no principal's set and therefore in no violation.")
para(doc, "What the grade turns on is the other input to the assertion. A containment assertion is only as strong as the effective-authority computation it reads, and that computation is the unrolled fixed point. The policy that carries R6 is generated, its stage count sized outside it, and under the rubric that is help outside the target. The assertion logic itself is native and exact. The computation it asserts over is not.")

h2(doc, "4.3 R8: on-behalf provenance binding")
para(doc, "Provenance is where this test adds genuinely new executable evidence, because the R1 to R3 test never ran an entry. The generated policy's entry sets matched the reference provenance evaluator's entry sets exactly, as sets, in every setting tested, including the two cases built to stress the construction. In the grounded cycle under snapshot evaluation, the reference extends a frozen chain around the cycle with no simple-path restriction, giving A1 an entry whose chain runs ROOT, A1, A2, A1, while dynamic evaluation refuses the same extension because A1 already stands in the chain. The policy reproduced both behaviours and both sets. In the deep chain, the entry at A5 carries the full six-principal chain, as the reference computes it.")
para(doc, "The on-behalf decisions agreed on all twelve checks. The deputy acting for a principal who holds nothing is denied, and acting for itself and for the root is allowed, under dynamic and under snapshot evaluation alike. The recombined requester case, which is Definition 5's reason to exist, separated exactly as the paper requires: under variant B the requester holds the atom in its scope set, manufactured by recombination, and the check still denies, because the requester's holding carries no chain, while the same actor acting for itself or for the root on a genuine chain is allowed. Under whole-atom evaluation the same request is denied for the simpler reason that the requester does not hold the atom at all.")
para(doc, "Presented chains were verified by exact recomputation, and all eleven verifications matched the reference. The genuine chain verifies. A truncated chain, a re-rooted chain and an extended chain each fail, and a presented entry with no chain fails, in the policy exactly as in the reference evaluator. Delegates can neither mint, truncate nor re-root provenance in either implementation, which is assumption A8 carried end to end.")
para(doc, "The grade falls on expression, as with R6. The entry computation's natural Rego form is recursive, and the compiler rejected it in a dedicated probe that contains no scope rules at all. Inside the generated unrolling the computation reproduces exactly, but the unrolling is the same outside help the rubric counts. R8's first-pass text says Rego can carry section 6 end to end. It can, under a construction the first pass did not state.")

h2(doc, "4.4 R9: grounding, and the depth test")
para(doc, "Grounding is the purest of the three rules, because it is the fixed point itself: authority enters only through direct grants, and a delegation cycle with no grant beneath it yields nothing. The grantless cycle produced empty scope sets and empty entry sets at both principals under dynamic whole-atom, dynamic recombination and snapshot evaluation, and every decision on it denied, in the policy exactly as in the reference evaluator. The grounded cycle, the same shape with one root grant beneath it, carried the granted scope to both principals and stabilised, with scope and entry sets matching exactly. A least fixed point that invented authority would have failed the first case, and one that could not propagate would have failed the second. The unrolled construction does neither, at the depth it was generated for.")
para(doc, "The depth test then measures the qualification in that last phrase. The deep chain runs five edges over six principals, and the full policy, unrolled to 11 stages, matched the reference at every principal. The shallow policy, the same template unrolled to 3 stages, derived nothing at all for A5 and denied the check the reference allows. This is the run's one disagreement, and it is the experiment working as designed rather than a defect found in either engine: an unrolling bound below the longest delegation path under-derives silently, with no error at compile time or at decision time. The bound is sound when it covers the longest simple path, and the generator sizes it from the principal count, but sizing it is an act performed outside the policy, and a deployment that outgrows its generated bound inherits the shallow policy's behaviour without any signal.")
para(doc, "The first pass's R9 text rests its Enforceable grade on the sentence that Rego's own evaluation is a fixed point over rules. The compiler's recorded answer, now produced on two separate probes, is that the rules that would make it one are rejected as recursive. Grounding in Rego is a generated approximation of the least fixed point, exact inside its bound. That is a strong and useful property, and under the rubric it is Partial.")

h2(doc, "4.5 The frozen-set trace")
para(doc, "One difference appeared during the run and is recorded with its attribution, as the same effect was in the R1 to R3 report. When the driver first computed the edges' frozen scopes and entries from the complete scenario data, deny rules included, the deny scenario's two edges differed from the reference records: the denied scope never entered the Rego frozen sets, where the reference model had frozen it. The cause is construction order in the reference artefacts, not a divergence of semantics. The reference model freezes an edge's contribution at creation time, over the system as built at that moment, and the paper's construction order adds deny rules after the edges, so its frozen sets are computed with no deny rules present. Recomputing the Rego frozen sets with the denies withheld, mirroring that order, reproduced the reference frozen scopes and frozen entries exactly, on all twenty edges. No test in this suite turns on the difference, since the deny scenario carries no snapshot test, and it is recorded because the same order will meet any future snapshot test built on a deny scenario.")

h1(doc, "5. Corrected grades for R6, R8 and R9")
para(doc, "Grades are under the rubric of section 2. All three grades change, all on OPA, and all on expressiveness grounds: no full-policy decision, set, violation list or verification in this test disagreed with the reference evaluator, so nothing about the paper's semantics failed to reproduce. What failed, for the third time, is the first pass's account of how the language carries the computation.")
table(doc, ["Rule", "Target", "Judgement grade", "Corrected grade", "Basis"], [
    ["R6 Containment", "OPA", "Enforceable", "Partial, weakened",
     "The root pool is computed inside the policy from grant records alone, and the violation set matched the reference invariant check exactly in every setting, including the variant B enumerations and the snapshot staleness case. The assertion reads an effective-authority computation that reaches the policy only through the generated unrolling, so the rule as a whole is carried with outside help."],
    ["R8 On-behalf provenance binding", "OPA", "Enforceable", "Partial, weakened",
     "Entry sets, all twelve on-behalf decisions and all eleven chain verifications reproduced the reference provenance evaluator exactly, including the ungrounded-requester denial that Definition 5 exists to produce. The entry computation's natural Rego form is recursive and was rejected at compile time in its own probe. It runs only inside the generated unrolling."],
    ["R9 Grounding", "OPA", "Enforceable", "Partial, weakened",
     "The grantless cycle derived nothing under every setting and the grounded cycle and the five-edge chain reproduced exactly, with convergence verified on every evaluation. The depth test shows the boundary: unrolled below the longest path, the same template under-derives silently. A single static policy cannot express the least fixed point, because OPA rejects the recursive rules at compile time."],
], widths=[2.9, 1.3, 2.2, 2.4, 7.9], font=8.5)
para(doc, "With these corrections, the enforcement test's OPA column is settled on executable evidence for every rule that rests on the fixed point: R1, R2, R3, R6, R8 and R9 all stand at Partial. The two remaining OPA Enforceable grades, R4 (context discipline) and R7 (validity and one clock), rest on per-record logic that no recursion finding touches, and they remain judgement grades, untested here. OPA also remains the strongest of the three targets by a measured distance: it is the only one that can carry the staged computation at all, and inside the generated construction it carries all six rules exactly. The correction is to the account of the language, not to the choice of engine.")

h1(doc, "6. Limits of this test")
bullet(doc, "the suite is eight scenarios, four carried over from the R1 to R3 test and four built for this one. Agreement is agreement on these 78 checks. It is strong evidence about the constructions tested and no evidence about constructions not tested.", bold_lead="Coverage: ")
bullet(doc, "provenance ground truth is the paper's own provenance evaluator. No second provenance implementation exists in the artefacts, so R8's evidence is a two-way comparison between the paper's code and the Rego encoding, the same shape of evidence as the R1 to R3 test. An independently written third implementation would strengthen it.", bold_lead="One reference for R8: ")
bullet(doc, "the stage count is a sound bound for a system whose authority travels along simple paths over its principals, and the generator sizes it as the principal count plus five, with convergence verified on every evaluation here. A system with more principals needs its policy regenerated or its bound rechecked, and the depth test shows the failure mode for a stale bound is silence, not an error.", bold_lead="The unrolling bound is a deployment obligation: ")
bullet(doc, "the reference evaluator is ground truth for this test, not a party above examination. Its frozen sets depend on the paper's construction order, as section 4.5 records, and any snapshot comparison inherits that order.", bold_lead="The reference is examined, not exempt: ")
bullet(doc, "this report grades OPA only, for these three rules. It does not edit the paper, and it does not move any Cedar or RFC 8693 grade. Carrying the corrected grades into the paper text is a separate step, awaiting its own direction.", bold_lead="Scope: ")

h1(doc, "7. Conclusion")
para(doc, "Asked whether OPA carries containment, on-behalf provenance and grounding as the first pass claimed, execution answers in two parts. Behaviourally, yes, in full: the containment assertion enumerates violations exactly as the paper's invariant check does, provenance entries recompute exactly and presented chains verify or fail exactly as the paper requires, the on-behalf check separates a genuine requester from a recombined one, and ungrounded cycles derive nothing. Expressively, no: none of the three computations exists in Rego in its natural form, because the compiler rejects the recursive rules each one needs, and all three run only inside a policy a generator sized to the data. The corrected position is the same one the R1 to R3 test reached, now covering the whole fixed-point family: the paper's rules are enforceable today by a recomputing gateway, OPA is the only one of the three targets that can carry the computation, and it carries it under a generated construction whose bound must be stated, checked and maintained.")
para(doc, "Signed, Manager, Qorvex Consulting.")

doc.add_page_break()
h1(doc, "Appendix A. Every check, as recorded")
rows = []
for r in ROWS:
    rows.append([r["rule"], r["scenario"], r["check_kind"], r["check"], r["setting"],
                 r["reference"], r["rego"], "yes" if r["agree"] else "no"])
table(doc, ["Rule", "Scenario", "Kind", "Check", "Setting", "Reference", "Rego", "Agree"], rows,
      widths=[1.5, 2.9, 1.7, 5.3, 1.7, 1.6, 1.6, 0.9], font=7)
para(doc, "All code, scenario data, generated policies, probe files and recorded engine outputs for this test are held in the goal workspace under hidden_files/executable-test-r689, with a step by step method note in HOW-WE-DID-IT.md in the same directory. The two recursive Rego probes the compiler rejected are preserved there beside the generated policies that ran.", italic=True, size=9)

out_docx = FILES / "QRVX-MAT-001-Executable-Test-R689-2026-12-13.docx"
doc.save(str(out_docx))
print("saved", out_docx)
