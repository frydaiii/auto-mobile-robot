# Delivery Risks and Sequencing Rationale

A Bolt is one build pass over a Unit, ending in verified working software. The sequence uses a value-first approach for the first integrated demonstration and tests motion safety risks early within dependent Units. The four Bolts follow the approved Unit dependency order. The team chose normal feature increments, with no separate initial end-to-end checkpoint. No numerical ranking or delivery dates have been assumed. [Delivery choices](delivery-planning-questions.md)

| Risk | Likelihood | Impact | Where it is addressed |
| --- | --- | --- | --- |
| Delayed fault observation lets a charging recovery race motion authorization (R-01) | Medium | Critical | B1/B2 define and exercise the gate/coordinator handoff, including an unobserved or newer fault and current explicit resume, before autonomous demo motion. |
| Physical drive window lacks issuance and invalidation semantics (R-02) | High | High | B3 verifies window grant, timing and authorization binding, expiry, stop, and reconnect behavior in a two-endpoint fixture. |
| Simulation and physical adapters diverge on required payloads (R-03) | High | High | B1 pins payload fields, units, and frames in the fixture. B3 runs the same conformance cases before claiming interoperability. |
| Avoidance works in motion but transient occupancy survives reload | Medium | High | B2 demonstrates both outcomes independently and measures retained wall agreement. |
| Interrupted writes exceed the recovery budget or corrupt the last valid save | Medium | High | B2 interrupts before and during save and measures the age of recoverable progress under the agreed workload. |
| Hardware, WiFi testing, or supervision unavailable | High | High | B3 verifies software with fixtures. B4 produces a candidate and holds physical release until commissioning passes. |

The first integrated feature demo follows B1 because B2 needs its simulation adapter. Physical integration uses the B2 runtime and C1 shared conformance contract. Versioned packaging follows those deliverables so evidence can bind to the packaged revisions. [Unit dependencies](../units-generation/unit-of-work-dependency.md) · [Contract findings](../contract-design/reviews/review-01.md)
