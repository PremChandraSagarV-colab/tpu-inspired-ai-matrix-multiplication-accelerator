# Architecture and simulation notes

## Hardware represented by Tile Lab

The original Logisim systolic project includes a `PE` circuit with 16-bit A and B operands, a 16-bit multiplier, a 16-bit adder, operand registers, an accumulator register, and a write-enable input. The `MMULT4` circuit instantiates sixteen PEs in a 4×4 mesh. The `SYSTOLIC_4X4` circuit wraps that compute core in a clocked controller and memory system.

Tile Lab represents the compute datapath and the dataflow schedule. It does not load or control the Logisim GUI, and it is not a gate-level `.circ` interpreter. It uses the same array size and word width, then makes the PE activity explicit in the browser.

## Dataflow and cycle schedule

For output cell `C[i,j]`, matrix multiplication is:

```text
C[i,j] = sum(A[i,k] × B[k,j]) for k = 0 … N−1
```

Operands travel through a two-dimensional array. A value from row `i` is skewed by its row/column position, while a B value moves down its column. In a 4×4 tile, PE `(i,j)` consumes reduction term `k` at local cycle:

```text
cycle = k + i + j
```

This schedule gives the familiar wavefront: one PE is active in the first cycle, activity grows toward the middle, then drains. A 4×4 tile takes `3 × 4 − 2 = 10` cycles and performs 64 MACs.

Each MAC updates the PE accumulator:

```text
accumulator = signed16(accumulator + A[i,k] × B[k,j])
```

`signed16` retains the low 16 bits and interprets the result as two's-complement. The web UI reports when values could overflow this accumulator.

## Larger matrices

The web backend exposes 4×4, 8×8, and 12×12 inputs. A 4×4 PE tile processes output tiles in row-major order. For every output tile, it walks through the reduction tiles and adds each tile's partial products to the output accumulator.

| Matrix | Tile grid | Tile runs | MAC operations | Modeled clock cycles |
| --- | ---: | ---: | ---: | ---: |
| 4×4 | 1×1 | 1 | 64 | 10 |
| 8×8 | 2×2 | 8 | 512 | 80 |
| 12×12 | 3×3 | 27 | 1,728 | 270 |

The larger-matrix schedule is a clear, serial tile-reuse model. It does not claim to match the instruction controller's exact cycle count for the original tiled Logisim circuit.

## Backend interface

The local Python server exposes:

- `GET /api/health` — simulator status, supported matrix sizes, and tile size.
- `POST /api/simulate` — JSON object with square integer matrices `a` and `b`.
- `POST /api/logisim-verify` — generates a native test vector for the 2×2 inputs and invokes Logisim Evolution's batch test-vector runner against `TPU_2x2_Parallel_MAC_Baseline.circ`.
- `POST /api/logisim-export` — packages a 2×2 circuit/test-vector bundle or the existing 4×4 RAM images.

The response includes the C matrix, one event list per modeled clock cycle, active PE coordinates, operand values, product, accumulator value, tile coordinates, and aggregate MAC/cycle counts. Invalid dimensions or out-of-range/non-integer values return HTTP 400 with a readable error.

For 2×2 mode, the 16 operand pins are unsigned 4-bit (0–15). A zero-extender widens each operand to the 9-bit multiplier inputs; each of the four 9-bit output lanes computes a two-term dot product, with a maximum result of 450. The browser schedule is a model; `logisim-verify` independently executes the combinational Logisim circuit against a generated vector and returns its pass/fail report. It does not claim that the circuit is the clocked systolic implementation shown by the schedule.

Example request:

```json
{
  "a": [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]],
  "b": [[2, 0, 0, 0], [0, 3, 0, 0], [0, 0, 4, 0], [0, 0, 0, 5]]
}
```

## Original Logisim memory flow

The Logisim top-level circuit has separate matrix A, matrix B, output, answer, and instruction memories. RAM state is stored separately from the `.circ` XML. For 4×4 operands, the **Export Logisim RAM images** button asks the backend for a ZIP containing 16-bit Logisim `v2.0 raw` images for A and B plus the four base instructions `1000 2000 3000 4000` from `INSTRUCTION_RAM_GENERATOR.xlsx`. Load each image into its matching memory (`RAM_A`, `RAM_B`, `INSTRUCTION_RAM`) using Logisim's **Load Image** menu, then enable Auto-Tick.

This transfers the entered operands into the circuit's actual RAM blocks. The browser cycle animation, MAC counts, and Matrix C remain the Python behavioral model; the app does not drive the external Logisim clock or retrieve the circuit's output RAM. Gate-level parity therefore requires checking Logisim's output memories manually. RAM export currently supports 4×4 only; larger web sizes use modeled tiling and have no generated Logisim instruction stream.
