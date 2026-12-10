# Physical acceptance

## Existing result

On 2026-12-08 the project operator reported that the corrected Audition
smoke test passed on the stock 3.15B5 unit. The report was an overall
result. Model, disk adapter and per-step timing were not individually logged.

- HFE SHA-256 `a3db33979c9d28a05af20280f283033be43f9994f54a91dafa75a79e0be80119`
- SYS SHA-256 `eb4282a7e238bd2c574537b10889f2e27e1982bb6b5da3c68e1416fae0ee23ae`

The tested Audition boots, waits for playback input and returns to the
stock environment. Its exact bytes were retained in the full-toolkit build.
RC2's prior automatic-exit finding is documented in [Audition](audition.md).

## Graphics and panel input

On 2026-12-09 the project operator reported all four steps passed on the
stock 3.15B5 test unit. The model badge and disk adapter were unrecorded.

The test uses the RC12 `media/graphics/HELLO.HFE` image with SHA-256
`12def436040cc292b2f1e39154941e9c592ca71f5b18ed1130f812a6138f936c`.

1. Cold boot without pressing a key displayed two long lines and two marks.
2. Pressing **Perc 4** (the upper-right Pad) displayed a marker at lower left.
3. Turning the data wheel moved the lower-right marker down counterclockwise
   and up clockwise.
4. Pressing **MAIN SCREEN** returned to stock Play/Record.

This result closes the planned graphics and panel input test for the
reported unit. MIDI, disk and resident examples retain their MAME evidence.
