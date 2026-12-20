# 2×2 matrix multiplier: viva notes

## One-minute explanation

This fork has a local browser frontend, a Python backend, and a verified clocked Logisim circuit. For a 2×2 input, the browser sends matrices A and B to Python. The backend validates unsigned values 0–15, computes C, and returns the four-cycle processing-element schedule. **Verify in Logisim** builds a native sequential vector and runs the actual four-PE circuit through Logisim Evolution 5.1.

A enters from the left and shifts right through registered PE outputs. B enters from the top and shifts down. Each PE multiplies its current A and B operands, adds the product to its accumulator on a rising clock edge, and forwards operands for the next cycle. Row 2 and column 2 are skewed by one beat so matching reduction terms arrive together. With A=`[[1,2],[3,4]]` and B=`[[5,6],[7,8]]`, the result is C=`[[19,22],[43,50]]`.

## Datapath and widths

- The browser accepts unsigned 4-bit matrix values: 0–15.
- PE A/B forwarding registers, multiplier, adder, and accumulator are 16-bit.
- One product is at most `15×15=225`; a two-term output is at most 450.
- Four PEs calculate C11, C12, C21, and C22 in parallel, with row and column wavefront delays.
- `WE11`, `WE12`, `WE21`, and `WE22` enable the accumulators. `CLK11`, `CLK12`, `CLK21`, and `CLK22` clock each PE; the generated test vector drives them in phase.

## Backend path

1. The browser POSTs matrices to `/api/simulate`.
2. `web/server.py` validates dimensions and value ranges, computes C, and returns one PE event list per modeled cycle.
3. The browser animates active PEs, product and accumulator values, cycle count, and the final matrix.
4. `/api/logisim-verify` builds a four-beat systolic input sequence. Each beat is bracketed by a low clock phase and a rising edge. It calls Logisim 5.1 on `TPU_2x2_Clocked_Systolic.circ` and checks all eight vector rows.
5. `/api/logisim-export` packages the clocked circuit, matrix inputs, vector, and run instructions.

The browser animation is driven by the Python schedule. The Logisim batch check separately executes the actual circuit and checks its sequential outputs.

## Larger matrices and fork scope

The 4×4, 8×8, and 12×12 browser modes use a Python tile-reuse model. The repository also preserves the original 4×4 Logisim projects and spreadsheets. This fork does not claim that larger browser matrices execute on the new 2×2 circuit, nor that the UI controls the original Logisim RAM/controller GUI.

## Tests

Run `python -m unittest discover -s web -v`. Tests cover input validation, result math, event schedules, the exported circuit/vector, larger behavioral modes, and actual Logisim execution when Java 21 and Logisim 5.1 are configured. The sample and maximum 4-bit matrix cases each pass all eight sequential rows.

## Likely questions

**Why are inputs skewed?** A and B travel through different numbers of registers before meeting at PE `(i,j)`. Delaying row 2 and column 2 aligns `A[i,k]` with `B[k,j]` on cycle `k+i+j`.

**What does each PE store?** It keeps the partial sum in a 16-bit accumulator and registers forwarded A/B values for neighboring PEs.

**How does the verification button work?** Python writes a native Logisim sequential test-vector file for the current matrices, starts Logisim Evolution 5.1 in batch mode, and reads the pass/fail report. It does not use GUI pin poking.

**Does this implement the complete original 4×4 accelerator?** The verified new circuit is a clocked 2×2 PE mesh. The original 4×4 controller and memory projects are preserved, and larger browser sizes are behavioral models. The frontend does not control or co-simulate those original RAMs.
