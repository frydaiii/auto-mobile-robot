# Practices Discovery Questions

## Context Already Established

The [practice draft](team-practices.md) and [evidence register](evidence.md) distinguish existing repository behavior from decisions still to make. Git history shows work on `main`, feature branches merged through pull requests, and a direct commit. There is no affirmed team practice yet. These questions choose how future work should proceed; prior history alone does not choose for you.

The existing 90% Python coverage floor remains in effect in every answer. The current delivery is local robot software, working simulation, and commissioning instructions, with physical qualification pending. No physical bumpers are installed for now; the motion-gate documentation now records that fact, and simulation gate settings remain unchanged. These questions do not reopen the approved mapping outcomes or select hardware behavior.

## Q1. [Project maintainer] Branches and merging changes

Which branch and merge approach should implementation work use? The integration branch is the branch that completed work is merged into. Recent history uses `main` with feature branches and merge commits, but it does not establish your preferred future approach.

A. Use small feature branches and merge into `main` with merge commits, preserving the individual commits; follow an explicit request to commit on the current branch when I make one.
B. Use small feature branches and squash each completed piece of work into one commit on `main`; follow an explicit request to commit on the current branch when I make one.
C. For my solo work, normally commit directly on `main`; use a separate branch when I ask for one or an implementation needs isolation.
X. Other (please specify)

[Answer]:C

## Q2. [Project maintainer] Prove a first integrated increment

Build a thin end-to-end slice first? A walking skeleton is a minimal version that runs the whole way through, built first to prove the pieces connect before the real features go in.

The existing manual mapping simulation is a useful foundation; it does not yet prove that the expanded long-term mapping features connect. The precise first increment would be planned later, keeping your early temporary-obstacle demonstration priority and all release outcomes.

A. Yes, first build and verify a minimal integrated increment before expanding the remaining capabilities.
B. No, do not require a separate first-increment checkpoint; plan and verify the work through the normal feature increments.
X. Other (please specify)

[Answer]:B

## Q3. [Project maintainer] Delivery to the laptop and eventual robot

How should completed software be delivered for use? The project currently has local build and launch instructions, with no established cloud deployment. Automated build/test checks are planned separately; they need not automatically start the robot or flash hardware.

A. Keep operator-controlled local installation, launch, and hardware commissioning using reproducible instructions. Automated checks may prepare and verify changes, with no additional packaging requirement.
B. Also prepare versioned software packages or release bundles automatically; installation, robot launch, and hardware flashing remain operator-controlled. Define the package format later.
C. The desired delivery approach is not yet defined; discuss it with me.
X. Other (please specify)

[Answer]:B

## Q4. [Developer] When to write tests

Existing tests and coverage reports do not establish whether tests were written before or after the implementation. Which ordering should new work follow? Every option keeps the existing 90% Python coverage floor and requires the relevant checks to pass; coverage does not select the ordering.

A. Test-after: implement each applicable testable layer, then write and run its tests before treating that work as complete.
B. Test-driven development (TDD): write a failing test first, implement enough behavior to pass it, then improve the code while tests remain passing.
C. Use a custom or mixed order; describe which checks come before implementation and which come afterward.
X. Other (please specify)

[Answer]:B

## Q5. [Developer] Code conventions and automated style checks

The project uses conventional Python and ROS layouts, separates pure helpers from ROS adapters, and requires LF line endings for shell scripts. No application formatter/linter configuration was found. How should future work handle style?

A. Follow existing language and nearby-file conventions, keep the helper/adapter separation and shell LF endings, and do not add a new mandatory formatter/linter as part of this choice.
B. Also introduce automated formatting and lint checks during the planned CI work; select suitable tools and their configuration later before adding them.
C. I have specific style rules or tools; describe them.
X. Other (please specify)

[Answer]:B

## Consolidated Summary Confirmation

- Q1 — Normally commit solo work directly on `main`; use a separate branch when requested or when implementation needs isolation.
- Q2 — Do not require a separate first integrated increment checkpoint; plan and verify normal feature increments.
- Q3 — Prepare versioned software packages or release bundles automatically. Keep installation, robot launch, and hardware flashing operator-controlled; define the package format later.
- Q4 — Use test-driven development: write a failing test first, implement enough behavior to pass it, then improve the code while tests stay passing. Retain the existing 90% Python coverage floor.
- Q5 — Keep existing language and nearby-file conventions, pure-helper/ROS-adapter separation, and shell LF endings. Introduce automated formatting and lint checks during planned CI work; select tools and configuration later before adding them.

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
