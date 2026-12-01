# U2 Laptop Mapping Scalability Requirements

| ID | Requirement | Verification |
| --- | --- | --- |
| NFR1.3 | Support one active session and one selected map on one target laptop, with the mapping load bounded by the approved 100 m² and two-hour fixture. Serialize operations that publish a map generation. Keep work queues and diagnostic history bounded. | Run the endurance fixture while status requests and checkpoints are active. Record peak resident memory, CPU, disk use, write amplification and queue high-water marks. Verify that exhaustion, slow storage and diagnostic overflow prevent unsafe backlogs. |
| NFR2.1 | Retain independent identities for multiple named maps and extend the same selected map over three save, restart and resume cycles without modifying the others. | Run with at least two named maps, verify the inactive map generation and digest are unchanged and measure cumulative newly mapped area on each cycle. |

## Sources

- [Approved requirements](../../../inception/requirements-analysis/requirements.md) and [contracts C1, C2, C5, C7](../../../inception/contract-design/contract-summary.md)
- [Unit 2 decisions](nfr-requirements-questions.md) and [functional design](../functional-design/functional-spec.md)
