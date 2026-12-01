# Practices Discovery Evidence

**Status: Interview integrated and summary confirmed; awaiting affirmation.** Conversation language: English. This is bounded source/metadata analysis plus the owner's practice choices; no project tests, builds, robot programs, installs, or dependency audits ran.

## Participants and Method

The release-engineering lead inspected the six CodeKB inputs, bounded git branch/history metadata, and selected project configuration for the initial draft. Collaborators are off, so no independent support review or contribution files are claimed. The owner answered Q1–Q5 in the [interview file](practices-discovery-questions.md) and confirmed the consolidated summary with `Looks correct`. The lead integrated those choices into the four outputs without repeating the source scan.

## Reverse Engineering Inputs

| Input | Evidence used |
| --- | --- |
| [Code structure](../../../../codekb/auto-mobile-robot/code-structure.md) | Three ROS packages, policy/adapter separation, tests and operation helper |
| [Technology stack](../../../../codekb/auto-mobile-robot/technology-stack.md) | Declared platform, build/test tooling, version-pinning limits |
| [Dependencies](../../../../codekb/auto-mobile-robot/dependencies.md) | colcon/ament setup, local build/launch flow, no identified lockfile or CI provisioning |
| [Quality assessment](../../../../codekb/auto-mobile-robot/code-quality-assessment.md) | 90% Python floor, historical validation boundaries, no identified style/CI configuration, hardware gaps |
| [Architecture](../../../../codekb/auto-mobile-robot/architecture.md) | Local ROS/Gazebo composition; current implementation versus future physical transport |
| [Business overview](../../../../codekb/auto-mobile-robot/business-overview.md) | Personal prototype, manual mapping baseline, software/simulation delivery and pending physical qualification |

## Directly Inspected Evidence

| ID | Inspection | Observation | Limit |
| --- | --- | --- | --- |
| E-01 | Initial lead: `git symbolic-ref --short HEAD`; `git branch --format` | Current and only local branch: `main` | Does not establish all remote or deleted branches |
| E-02 | Initial lead: latest eight git subjects; integration: `git rev-parse HEAD` | PR #1 merged at `9047b4a`; PR #2 merged at `37c6685`; head remains `0f9434455dde9cbb472dcda53754473c7912b49f` | History does not establish a mandatory future merge strategy or review policy |
| E-03 | Initial lead: `ros2_ws/.coveragerc:1–13` | Branch measurement; application/launch Python source set; `fail_under = 90` | No fresh measurement; C++ and assets outside this source set |
| E-04 | Initial lead: `.gitattributes:1` | `*.sh text eol=lf` | No additional repository-wide style tooling established |
| E-05 | Initial lead: `ros2_ws/src/amr_bringup/setup.cfg:1–4` | Executable install directories | Not a formatter/linter configuration |
| E-06 | Initial lead: simulation CMake configuration | ament/CMake native plugin, C++17, asset installation | Does not establish a full style policy |
| E-07 | Initial lead: team/org/inception rules | Team sections were unpopulated templates; org supplied suggested defaults | Suggestions were not affirmed project facts |
| E-08 | Owner: Q1–Q5 and consolidated confirmation | Q1 C; Q2 B; Q3 B; Q4 B; Q5 B; `Looks correct` | Separate affirmation and promotion remain pending |

## Interview Decisions

| Question | Selected answer | Integrated practice |
| --- | --- | --- |
| Q1 — Branches and merging | C | Normally commit solo work directly on `main`; use a separate branch when requested or implementation needs isolation |
| Q2 — First integrated increment | B | No separate first-increment checkpoint; plan and verify normal feature increments |
| Q3 — Delivery | B | Automatically prepare versioned packages or release bundles; installation, robot launch, and hardware flashing remain operator-controlled; define the format later |
| Q4 — Test ordering | B | TDD: failing test first, implement to pass, then improve with tests passing; retain the existing 90% Python floor |
| Q5 — Style automation | B | Retain existing conventions, helper separation, and shell LF; introduce automated formatting/lint during planned CI, selecting tools/configuration later |

The confirmed choices replace the draft's proposed feature-branch default, separate first integrated increment, and test-after fallback. They add the requested future packaging and style automation. No tooling was selected or installed during integration.

## Remaining Design Choices

- Package/bundle format and release/versioning mechanics are deliberately deferred to later delivery and CI work, as Q3 permits.
- Formatting/lint tools and configuration are deliberately deferred until planned CI work, as Q5 permits.
- No new mandatory merge style was selected for exceptional branches; the normal solo path is direct work on `main`.

These downstream choices leave no interview answer unresolved and do not expand the approved product scope.

## Evidence Limits and Constraints to Preserve

- The CodeKB's 25-test and 95.35% coverage figures are historical results attributed to `ros2_ws/VALIDATION.md`; they were not rerun here. Existing test presence did not establish testing cadence; the owner explicitly selected TDD.
- No application CI/style configuration was identified in the earlier assessment. Discovery did not perform a new full source scan or inspect installed package versions.
- No physical bumpers are installed now. Bumper feedback remains simulated; unchanged `require_bumpers: true` would block hardware motion without fresh publishers. No replacement physical collision detector or new stopping policy is selected here.
- Hardware readiness, wireless behavior, endurance, map accuracy, dynamic-map handling, and charging recovery remain separate implementation or validation obligations. Practice choices do not lower approved outcomes or coverage.
- Integration changed only the four Practices Discovery outputs, with no project source, configuration, branch, or active-space memory changes. Affirmation and promotion remain pending.
