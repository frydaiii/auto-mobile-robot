# C3 physical link wire format

One authenticated message occupies one UDP datagram. Integers and IEEE 754
single-precision values are big-endian unless the table specifies otherwise.
Opaque identifiers use 16 bytes. The datagram limit is 1200 bytes for
observations and 256 bytes for control. Credentials come from local
commissioning.

## Frame

| Offset | Bytes | Field |
| --- | --- | --- |
| 0 | 1 | Version 1 in the high nibble, reserved-zero flags in the low nibble |
| 1 | 1 | Message kind |
| 2 | 2 | Payload size, excluding header and tag |
| 4 | 16 | Connection epoch, all zero for the first two hello messages |
| 20 | 4 | Sequence, zero during hello |
| 24 | Variable | Payload |
| After payload | 32 | HMAC-SHA256 over header and payload |

## Payload

| Kind | ID | Payload fields in order |
| --- | --- | --- |
| Hello init | 1 | Laptop identity padded to 16 UTF-8 bytes, 2-byte versions mask with bit zero set, laptop nonce |
| Hello challenge | 2 | 1-byte selected version, controller boot epoch, controller nonce, laptop nonce echo |
| Hello confirm | 3 | New connection epoch, controller nonce echo |
| Observation | 4 | 1-byte stream code, 8-byte controller monotonic sample time in ns, stream-specific data |
| Controller health | 5 | 8-byte controller monotonic time in ns, boot epoch, three 1-byte statuses for LiDAR/encoders/IMU, 1-byte drive state, 1-byte cause |
| Drive permission | 6 | Session and authorization identifiers |
| Drive | 7 | Session, authorization and window identifiers, linear m/s and angular rad/s as 4-byte floats, 8-byte controller-monotonic validity deadline in ns |
| Stop | 8 | Session and authorization identifiers |
| Ack | 9 | 4-byte request sequence, window identifier, 8-byte controller-monotonic window expiry in ns. Window and expiry are zero when acknowledging Stop. |

Streams use their own sequence values. LiDAR (stream 1) carries a 4-byte scan
ID, 1-byte sector index and 1-byte sector count, followed by 180 2-byte
ranges in millimetres. Both sectors share one scan ID, sequence and sample
time. Zero denotes an empty bin. Encoders (stream 2) carry left/right signed
positions in rad, then left/right signed velocities in rad/s, as four floats.
IMU (stream 3) carries angular velocity in rad/s and linear acceleration in
m/s², with three floats each in X/Y/Z order.

Health status is 0 missing, 1 fresh, 2 stale, 3 invalid. Drive state is 0
stopped, 1 authorized, 2 inhibited. Cause is 0 none, 1 required input, 2
watchdog, 3 window expired, 4 motor output fault.

The first two hello messages use the 32-byte pre-shared key. The confirm and
later frames use the session key derived with HMAC-SHA256 under that key over
the ASCII bytes `c3-sess-v1` followed by the connection epoch, controller
epoch, laptop nonce, and controller nonce. The controller invalidates its
previous drive window only after the new confirm authenticates. The first
authenticated health response establishes the laptop's active connection.
Controller-local expiry and independent watchdog checks remain authoritative
when laptop time estimates drift or delivery is delayed.

The shared vector in `host/wire_vector.txt` contains a stop datagram signed
with the test key consisting of bytes 0 through 31. It is for software
conformance checks only.
