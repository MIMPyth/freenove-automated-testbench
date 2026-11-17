# Wiring: successful physical layout

This layout preserves the first light-measurement project's sensor connections and adds the LED beside it. Disconnect USB before moving parts. Use an ordinary two-legged LED, a 220 Ω LED resistor, and a separate 10 kΩ sensor resistor.

## Complete pin and hole list

| Component or wire | Connection | Purpose |
| --- | --- | --- |
| Photoresistor | a1 and a5 | Light-sensitive part of divider; either orientation |
| 10 kΩ resistor | b5 and b10 | Divider return to ground |
| Power wire | Board 5V → e1 | Sensor supply |
| Sensor wire | Board A0 → e5 | Reads the divider midpoint |
| Main ground wire | Board GND → e10 | Shared ground |
| LED long leg, anode (+) | b2 | Receives current through 220 Ω resistor |
| LED short leg, cathode (−) | b4 | Returns to ground |
| 220 Ω resistor | d2 and d8 | Limits LED current |
| Control wire | Board digital ~9 → e8 | PWM LED output |
| Ground jumper | e4 → d10 | Shares the existing ground at row 10 |

The flat edge of the LED body identifies the cathode if the leads were trimmed. Confirm the control socket is **~9**, not 8. Wire color does not identify a pin; follow the board labels.

```text
5V ── photoresistor ──┬── 10 kΩ ── GND
                     │
                     A0

D9 ── 220 Ω ── LED anode (+) → cathode (−) ── GND
                 light shines toward photoresistor
```

## Breadboard view

```text
Row       a         b         c         d         e
 1       LDR                                      5V
 2                 LED +              220 Ω
 3
 4                 LED −                         GND jumper ─┐
 5       LDR      10 kΩ                            A0         │
 6                                                           │
 7                                                           │
 8                                    220 Ω       D9         │
 9                                                           │
10                10 kΩ                ◄─────────────────────┘
                                                  board GND
```

Repeated component names indicate the two ends of the same part. Holes a–e in one numbered row are connected internally. Adjacent numbered rows are separate. The f–j half is unused.

## Optical placement

Aim the LED's rounded tip at the photoresistor's zigzag face. Gently adjust the component bodies toward a 5–10 mm face-to-face gap if the leads allow it; the precise spacing in the evidence photograph was not measured. Never let bare leads touch. A cardboard hood can reduce ambient-light interference. Keep position, shadows, and room lighting steady during a test.

![Physical circuit used for the passing run](images/physical-wiring.png)

The photograph documents the assembled circuit. The table provides the intended hole locations where wires obscure the photo.
