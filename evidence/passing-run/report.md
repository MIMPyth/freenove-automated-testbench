# Physical hardware test report

Overall: **PASS**

Source: physical USB readings. Values are relative ADC counts, not lux.

- PASS: USB request/reply: PING acknowledged
- PASS: Reject UNKNOWN: Explicit error reply received
- PASS: Reject LED -1: Explicit error reply received
- PASS: Reject LED 256: Explicit error reply received
- PASS: Reject LED abc: Explicit error reply received
- PASS: Reject XXXXXXXXXXXX: Explicit error reply received
- PASS: Parser recovery: Valid command accepted after invalid/overlong input
- PASS: Cycle 1: optical response: on-minus-off=207.0 ADC; required=25.0
- PASS: Cycle 1: return to baseline: baseline change=1.0 ADC; allowed=82.8
- PASS: Cycle 2: optical response: on-minus-off=207.0 ADC; required=25.0
- PASS: Cycle 2: return to baseline: baseline change=1.0 ADC; allowed=82.8
- PASS: Cycle 3: optical response: on-minus-off=207.0 ADC; required=25.0
- PASS: Cycle 3: return to baseline: baseline change=1.0 ADC; allowed=82.8
- PASS: Idle watchdog: optical off state: idle=610.0, off=607.0, on=814.0 ADC; requires distinguishable on/off levels