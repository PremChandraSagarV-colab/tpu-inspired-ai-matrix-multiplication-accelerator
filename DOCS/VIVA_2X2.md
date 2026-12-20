# 2×2 matrix multiplier: viva notes

## One-minute explanation

Matrix multiplication computes each output as a dot product: `C[i,j] = Σ A[i,k] × B[k,j]`. In this demo, A and B are 2×2 matrices. The browser sends entered values to the local Python backend, which validates the 4-bit unsigned inputs, calculates the output and returns a cycle schedule for four processing elements. With A = `[[1,2],[3,4]]` and B = `[[5,6],[7,8]]`, the output is `[[19,22],[43,50]]`.

The downloaded Logisim circuit has four combinational dot-product lanes. Each lane contains two 9-bit multipliers and one 9-bit adder. The lane outputs are `C11=1×5+2×7=19`, `C12=1×6+2×8=22`, `C21=3×5+4×7=43`, and `C22=3×6+4×8=50`.

## Datapath and widths

- A and B entries are unsigned 4-bit values, so each input is 0–15.
- Each 4-bit lane input passes through a zero-extender before reaching a 9-bit multiplier input.
- One product is at most `15×15 = 225`, which needs 8 unsigned bits.
- A two-product sum is at most `225+225 = 450`, which fits in 9 unsigned bits (range 0–511).
- Each of four output lanes computes one result independently and in parallel.

The circuit repeats operand values on labeled input pins to keep each lane easy to inspect. For example, the C11 lane uses `C11_A11`, `C11_B11`, `C11_A12`, and `C11_B21`.

## What the four-cycle browser trace means

The browser backend builds a systolic-style wavefront model for explanatory purposes. PE `(i,j)` consumes reduction term `k` at local cycle `k+i+j`. For a 2×2 array the active MAC counts by cycle are `1, 3, 3, 1`, totaling eight products. This schedule shows how skew can align matching A and B terms.

The supplied Logisim `.circ` is a **combinational baseline**. It has no clocked operand forwarding, accumulator registers, controller/FSM, RAM, instruction decoder, or START/DONE interface. Its outputs are mathematically the same, but its internal timing is not the browser schedule. The current browser does not drive or read Logisim.

## Backend path

1. The browser reads the editable matrices and POSTs JSON to `/api/simulate`.
2. The Python server checks matrix dimensions and enforces the 0–15 input range in 2×2 mode.
3. The server computes C and emits the event list for each modeled cycle, including PE location, operands, product, accumulator, and output cell.
4. The browser uses that response for the result table, PE highlights, counters, playback, and trace.
5. `/api/logisim-verify` creates a native test vector, runs Logisim Evolution batch mode on the actual `.circ`, and returns the pass/fail report to the browser.
6. `/api/logisim-export` packages the baseline `.circ` with matrix values and lane-by-lane expected inputs for manual inspection in Logisim.

## Tests and evidence

The Python suite covers the sample result, cycle event counts, input validation, native vector mapping, package contents, and 4×4/tiled behavioral modes. Logisim Evolution 4.0.0 batch test-vector mode evaluated the actual `.circ` and reported `Passed: 1, Failed: 0`. The GUI remains locked, so manual Poke-tool entry and visual pin inspection have not been done.

## Likely questions

**Why use four lanes?** Each output cell is an independent dot product, so four lanes can compute the four C cells at the same time.

**Why 9-bit outputs?** The maximum sum for two 4-bit unsigned products is 450, which is larger than 8-bit capacity (255) but smaller than 9-bit capacity (511).

**Is this already a complete systolic accelerator?** No. The Logisim file is a combinational parallel-MAC baseline. A complete systolic implementation still needs registered A/B forwarding, partial-sum registers, a sequencer, and input/output storage.

**What does the browser simulate?** It calculates the result and animates a modeled wavefront. The separate **Verify in Logisim** action runs the actual combinational `.circ` through Logisim's native test-vector runner and compares its outputs. That batch check is not a clocked co-simulation of the wavefront.

**What would be next?** Refactor a MAC lane as a PE, add A/B/accumulator registers, connect four PEs with neighbor forwarding, then add an FSM for load/compute/store/done and verify the Logisim outputs against the backend.
