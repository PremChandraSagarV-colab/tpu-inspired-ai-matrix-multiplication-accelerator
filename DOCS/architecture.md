# Architecture and simulation notes

## Verified 2×2 hardware

`TPU_2x2_Clocked_Systolic.circ` is a standalone Logisim project with two circuits: `TileLab_PE` and `SYSTOLIC2X2_CLOCKED`. The top level contains four copies of the PE logic flattened into one drawing, which makes every external test pin explicit and avoids ambiguous subcircuit pin mapping.

Each PE has 16-bit A and B forwarding registers, a 16-bit multiplier, a 16-bit adder, a 16-bit accumulator register, a write-enable input, and a clock input. The A forwarding output connects to the PE immediately to its right. The B forwarding output connects to the PE directly below. C11, C12, C21, and C22 expose the four accumulator values. Tile Lab accepts unsigned 4-bit matrix values (0–15); the circuit's PE datapath and outputs are 16-bit. A 2×2 product is at most 450, within the datapath range.

```text
A1 ──▶ [PE11] ──A──▶ [PE12]       B1 ↓       B2 ↓
          │                 │     [PE21] ──A──▶ [PE22]
          B                 B        │             │
          ▼                 ▼       C21           C22
         [PE21]            C12
          │
         C11
```

Conceptually, A advances right and B advances down; each PE's own accumulator retains its partial sum. Every rising clock edge updates both forwarding registers and the accumulator when WE is high. The top-level test vector drives the four per-PE clocks together and asserts write-enable for all four lanes.

For output `C[i,j]`, reduction term `k` reaches PE `(i,j)` at cycle `k+i+j`. With matrices `A=[[1,2],[3,4]]` and `B=[[5,6],[7,8]]`, injection is skewed as follows:

| Beat | A1 | A2 | B1 | B2 | Products completed |
| ---: | ---: | ---: | ---: | ---: | --- |
| 0 | A11 | 0 | B11 | 0 | C11 term 0 |
| 1 | A12 | A21 | B21 | B12 | C11 term 1; C12/C21 term 0 |
| 2 | 0 | A22 | 0 | B22 | C12/C21 term 1; C22 term 0 |
| 3 | 0 | 0 | 0 | 0 | C22 term 1; drain |

The native vector alternates a low phase and rising edge for each beat. It checks intermediate outputs and the final `[[19,22],[43,50]]`. Eight of eight rows pass in Logisim Evolution 5.1. The browser button generates the same sequence for the current inputs and executes the actual circuit in batch mode.

## Frontend and backend

- `web/index.html` renders matrix inputs, cycles, active PEs, MAC counters, and output matrix.
- `POST /api/simulate` validates input and returns the result plus a cycle event timeline. Events include PE row/column, operands, product, accumulator, and destination cell.
- `POST /api/logisim-verify` creates sequential `<set>/<seq>` test rows, invokes the 5.1 batch runner on the clocked `.circ`, and reports pass/fail to the browser.
- `POST /api/logisim-export` packages the 2×2 `.circ` and generated vector, or exports the original 4×4 RAM images.

The Python model supplies the animation and reference result. Logisim's test-vector runner independently executes the gate-level 2×2 circuit; the frontend does not drive the Logisim GUI or scrape its pins.

## Larger matrices and original designs

The 4×4, 8×8, and 12×12 web modes are software models. The backend reuses a 4×4 schedule tile across output and reduction tiles. It does not claim that these larger operations are executed by the new clocked 2×2 `.circ` or by the original controller.

The upstream `MMULT_SYSTOLIC.circ` and `MMULT_TILING.circ` projects remain intact. They include a 4×4 PE mesh, controller, memories, and tiled-design circuits. Their presence is separate from the verified 2×2 circuit; no claim is made that the browser uploads matrices into those memories or reads result RAM from the GUI.

## Number formats

The 2×2 frontend validates unsigned 4-bit values, while PE registers, multiplier, adder, and output pins are 16-bit. A 4-bit product is at most 225; two products total at most 450. The backend reports a 16-bit circuit result width for this mode. Larger behavioral modes use signed 16-bit values and model two's-complement accumulator wrap.
