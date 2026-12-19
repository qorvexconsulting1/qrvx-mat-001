# Stage 3 Lab — Artefact Notes

What changed in this folder after the lab was first published, why, and
on whose authority. Recorded December 19, 2026, during the independent
spot re-run of the Stage 3 battery (Principal's verdict on that re-run:
consistent with the December 16 run; workboard log, December 19, 14:10
EST).

## 1. requirements.txt — corrected to the exact pip freeze of the run environment

First published (commit f22f4b8, December 16, 2026) with 15 pins read
from the lab environment's metadata. Those pins cannot be installed
together: openai==3.71.0 conflicts with crewai 1.15.52 (requires
openai<3,>=2.30.0) and langchain-openai 1.8.10 (requires
openai>=2.45.0), and pip refuses with ResolutionImpossible. The image
therefore could not be built as first published.

On the Director's decision (December 19, 2026, 11:56 EST),
requirements.txt was corrected to match, exactly, the full pip freeze
of venv3 — the environment the December 16 Stage 3 runs actually
executed in. The freeze (285 packages) is preserved at
`review/venv3-pip-freeze-2026-12-16.txt` in this repository. The
correction landed on main as commit
46c125414d2f2e369feb675f716d91ea62ccb98f.

The freeze itself holds conflicting pairs: crewai==1.15.52 next to
openai==3.71.0, and `pip check` on venv3 lists further standing
conflicts (crewai against aiofiles~=24.1.0 and mcp<2; instructor
1.15.4 against openai<3 and jiter<0.15; autogen-core 0.7.5 against
protobuf~=5.29.3, where the freeze holds 7.37.0). The recorded
environment was built by staged installs in which later installs
replaced earlier pins and pip's conflict warnings were left standing;
the runs executed in that state. Independent corroboration
(December 19, 2026): tracebacks in the December 16 run logs cite
file and line numbers that exist only in the freeze's versions of
httpx2, httpcore2 and anyio, and only openai 3.x pulls in httpx2 —
so openai 3.x really ran in venv3 next to crewai 1.15.52.

## 2. Dockerfile — the install line uses pip --no-deps

A plain `pip install -r requirements.txt` against the corrected pins
fails again on the same standing conflicts (verified December 19,
2026: the resolver stops at protobuf==7.37.0 against autogen-core
0.7.5). The only faithful way to recreate a conflicted environment
is to install the pins without dependency resolution.

Change: Dockerfile line 24, `pip install --no-cache-dir -r` becomes
`pip install --no-cache-dir --no-deps -r`. One line, nothing else.

Authority: pre-approved by the Director in advance and conditionally
(December 19, 2026, 12:31 EST — plain install first, --no-deps only
on failure), and confirmed by the Director directly to the operator
before the change was made (about 12:44 EST). The change was first
committed on branch `rerun-2026-12-19` as commit
15076bb5479c2f6e2f4ce84ca1cdfff192708400, and the identical line was
applied to main on December 19, 2026, with these notes. The branch
additionally carries the re-run evidence (commit
6ca922725c2f2ec987c7367f45d44d1bd3bcab55); in git-history terms the
branch itself remains unmerged, and merging it is the Director's
call.

Build record: with both corrections, the image built successfully on
December 19, 2026 (image `qrvx-mat-001-stage3-lab:rerun-2026-12-19`,
id sha256:fec84976a133c4dfe40a66d0b0fc9a90f8b9d9fc6a831ef0c76aa19da4ae118e),
and the package list inside the image equals the venv3 freeze
exactly (sorted diff empty, ignoring pip/setuptools/wheel).

## 3. README.md — the CI claim corrected

The README's verification section described a GitHub Actions
workflow as this lab's build proof. No such workflow exists in this
repository, and no GitHub Actions run has ever executed for it; the
workflow file was drafted locally on December 16, 2026 and could
not be carried by the publishing route used for this repository.
The section now states that both verification tiers are run by
hand, and records the December 19, 2026 build as the build proof.
The workflow draft remains in the project's local records, unused.
