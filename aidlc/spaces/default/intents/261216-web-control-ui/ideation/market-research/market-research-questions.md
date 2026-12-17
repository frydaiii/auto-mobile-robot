# Market Research & Competitive Analysis — Clarifying Questions

## Q1. [Robot Operator] Existing robotics UI tools tried or considered

In Intent Capture, you confirmed the goal of replacing separate terminal keyboard control and desktop visualization windows with one browser screen for manual driving and known-vs-discovering map visibility. Which existing desktop or web-based robotics operator tools have you already used or evaluated, and what was your main friction with them?

A. Only standard desktop visualization and terminal keyboard tools so far — they require multiple windows on the host computer and do not work smoothly from a phone or tablet during floor runs
B. Tried general-purpose browser robotics dashboards (such as Foxglove, Vizanti, or similar open-source panels), and found them too heavy, complex to configure, or mismatched to a focused manual-drive + map workflow
C. Evaluated existing open-source web teleop/map panels, but none cleanly handle both the manual-mode safety interlock and automatic known-map versus discovering-map visibility out of the box
D. Have not evaluated any external browser robotics tools yet — want a clear comparison of existing options before committing
X. Other (please specify)

[Answer]:A

## Q2. [Product Owner] Build vs. adopt posture

General-purpose open-source and commercial robotics web dashboards exist alongside custom project-built operator UIs. What build-vs-adopt direction best fits your goals for this project?

A. Build a focused, lightweight web UI tailored specifically to this robot's manual-mode rules and known-vs-discovering map workflow (full control, minimal operator clutter)
B. Adopt or configure an existing open-source browser robotics dashboard if one meets the confirmed v1 needs with minimal custom glue
C. Hybrid — build a clean, minimal project-owned operator page while reusing proven open-source browser/robotics components where practical rather than reinventing rendering from scratch
D. Open — compare pure build, off-the-shelf adoption, and hybrid trade-offs first so I can decide based on maintenance effort and fit
X. Other (please specify)

[Answer]:B

## Q3. [Product Owner] Non-negotiable constraints on external or off-the-shelf tools

Intent Capture excluded user accounts, cloud hosting, and internet-exposed remote access outside the local network. When evaluating off-the-shelf or open-source alternatives in Market Research, which additional product constraints are non-negotiable? (select all that apply)

A. Zero external cloud accounts, paid seats, or internet connectivity required to load and operate the UI locally
B. Permissive open-source licensing only (no proprietary runtime lock-in or commercial-tier feature gates)
C. Lightweight runtime and browser footprint suitable for running alongside robot software on a laptop or onboard computer and viewing smoothly on mobile browsers
D. Direct, uncluttered operator experience without requiring the user to assemble or maintain complex multi-panel dashboard layouts every session
E. No additional constraints beyond the confirmed Intent Capture boundaries
X. Other (please specify)

[Answer]:A B C

## Q4. [Product Owner] Table-stakes expectations vs. project-specific differentiators

Comparing existing solutions helps separate standard capabilities any tool provides from the workflow behaviors specific to this robot. Which aspect is most important as the differentiator over generic off-the-shelf tools?

A. Seamless, automatic distinction between localizing on an already-discovered map versus viewing a live discovering map, paired with a strict manual-mode-only driving interlock
B. Instant zero-setup usability on both desktop/laptop and phone/tablet browsers during floor walks (touch- and keyboard-friendly in one screen)
C. Tight alignment with this repository's existing long-term mapping workflow so future autonomous status views can build on the same operator screen
D. All of the above (mode-interlocked manual driving + automatic known/discovering map clarity, desktop-and-mobile ergonomics, and alignment with this robot's roadmap)
X. Other (please specify)

[Answer]:A

## Q5. [Product Owner] Target audience and reuse horizon

Intent Capture established that you are the sole stakeholder and operator for v1. For market sizing and positioning context, how should this initiative treat its addressable audience and long-term positioning?

A. Strictly an internal/personal operator capability for this single robot repository (target audience = 1 solo builder/operator; optimize exclusively for low maintenance and operational clarity, with commercial TAM/SAM marked not applicable)
B. Primarily for this personal robot now, with potential reuse across future personal or lab robots by the same owner
C. Potential open-source showcase or reference UI for other solo mobile-robot builders facing the same terminal-plus-desktop friction
D. Not yet defined
X. Other (please specify)

[Answer]:A

## Consolidated Summary Confirmation

- **Q1 (Existing robotics UI tools tried)**: Only standard desktop visualization and terminal keyboard tools have been used so far; they require multiple host windows and do not work smoothly from a phone or tablet during floor runs (`A`).
- **Q2 (Build vs. adopt posture)**: Prefer adopting or configuring an existing open-source browser robotics dashboard if one meets the confirmed v1 needs with minimal custom glue (`B`).
- **Q3 (Non-negotiable constraints on external tools)**: Must operate 100% locally with zero external cloud accounts, paid seats, or internet connectivity (`A`); must use permissive open-source licensing with no proprietary lock-in or commercial-tier gates (`B`); and must keep a lightweight runtime and browser footprint that runs alongside robot software and views smoothly on mobile browsers (`C`).
- **Q4 (Key differentiator over generic tools)**: Seamless, automatic distinction between localizing on an already-discovered map versus viewing a live discovering map, paired with a strict manual-mode-only driving interlock (`A`).
- **Q5 (Target audience and reuse horizon)**: Strictly an internal/personal operator capability for this single robot repository (1 solo builder/operator; optimize for low maintenance and operational clarity, with commercial TAM/SAM marked not applicable) (`A`).

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
