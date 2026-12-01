# Unit Dependencies and Integration

The YAML defines direct code and verification dependencies. It permits the simulation profile to be built and tested separately from the hardware profile. Delivery Planning owns economic sequencing and demo scheduling.

```yaml
units:
  - name: u1-simulation-adapters
    kind: library
    depends_on: []
  - name: u2-laptop-mapping
    kind: service
    depends_on: [u1-simulation-adapters]
  - name: u3-robot-integration
    kind: service
    depends_on: [u1-simulation-adapters, u2-laptop-mapping]
  - name: u4-release-packaging
    kind: packaging
    depends_on: [u1-simulation-adapters, u2-laptop-mapping, u3-robot-integration]
```

| Consumer | Provider | What crosses the boundary | Verification |
| --- | --- | --- | --- |
| U2 | U1 | Shared robot observations, health reporting, and gated drive access. The simulation implementation and fixture satisfy the same interface. | Exercise autonomous exploration and both temporary-obstacle outcomes in simulation. Confirm manual simulation regression behavior separately. |
| U3 | U1 | The physical adapter implements the same observations, input-health, and drive contract with a WiFi connection to the ESP32-S3. | Run contract-level cases for fresh, missing, stale, and delayed data and commands. |
| U3 | U2 | The physical adapter participates in the laptop runtime. The laptop service consumes physical observations and the physical stop layer operates independently on command loss. | Run the integrated laptop service with the physical-profile software fixture. Repeat the actual hardware path during supervised commissioning. |
| U4 | U1, U2, U3 | Build and test entry points, software artifacts, and platform profiles. | Run CI on the versioned sources, package reproducibly, and identify evidence by profile and version. |

No two Units are independent in this graph. Independent tests and design tasks inside a Unit can proceed against fixtures, but the full verification of a dependent Unit requires the providers named above.

## Sources

- [Component catalogue](../domain-design/components.md) and [architecture decisions](../domain-design/decisions.md)
- [Approved requirements](../requirements-analysis/requirements.md) and [user stories](../user-stories/stories.md)
- [Confirmed Unit choices](units-generation-questions.md)
