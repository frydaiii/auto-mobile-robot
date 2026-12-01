# Delivery Team Allocation

A Bolt is one build pass over a Unit, ending in a verified result. The planned developer is the same for all four Bolts in this solo workflow. The project owner makes acceptance and commissioning decisions.

| Bolt | Planned implementer | Verification responsibilities | Owner involvement |
| --- | --- | --- | --- |
| B1 | aidlc-developer-agent | Shared fixtures, simulation gate, and manual regression | Review adapter behavior |
| B2 | aidlc-developer-agent | Session, mapping, durability, and simulated obstacle and recovery checks | Review first integrated simulation demo |
| B3 | aidlc-developer-agent | Physical adapter, firmware, and software fixture evidence | Coordinate supervised robot access and assess commissioning evidence |
| B4 | aidlc-developer-agent | CI, artifact reproduction, and release instructions | Control installation, launch, firmware flashing, and physical release decision |

Use serial work on the agreed main integration branch. [Team practices](../practices-discovery/team-practices.md) · [Bolt plan](bolt-plan.md)
