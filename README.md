# TPU-Inspired Matrix Multiplier and Tile Lab

Tile Lab is a local browser workbench for matrix multiplication. It sends matrix values to a Python backend, shows per-cycle processing-element activity, and reports the result. The repository also includes the original 4×4 Logisim projects and a separate 2×2 Logisim parallel-MAC baseline.

## Run Tile Lab on Windows

1. Install Python 3.10 or newer.
2. Double-click `start_tile_lab.cmd`, or run `python web/server.py` in this folder.
3. Open [http://127.0.0.1:8000](http://127.0.0.1:8000).
4. Choose 2×2 for the supplied demo, edit matrices A and B, and select **Run simulation**. The backend returns the output matrix and a four-cycle explanatory wavefront trace. The 4×4, 8×8, and 12×12 behavioral modes remain available.

The server uses Python's standard library and binds to loopback. Matrix data stays on this machine.

## 2×2 Logisim circuit

[`TPU_2x2_Parallel_MAC_Baseline.circ`](TPU_2x2_Parallel_MAC_Baseline.circ) is a **combinational 2×2 matrix-multiplication datapath** built from four parallel dot-product lanes. Each lane has two 9-bit multipliers feeding one 9-bit adder:

```text
Cij = Ai1 × B1j + Ai2 × B2j
```

All four outputs are computed in parallel. The inputs are unsigned 9-bit ports; the intended demo inputs are 0–15, giving a maximum output of 450.

The browser does not control Logisim or read its output pins. The 2×2 browser trace is a backend schedule model; the downloadable Logisim circuit is a combinational baseline and must be entered and checked in Logisim separately. It is not a finished clocked systolic accelerator.

### Run the sample in Logisim

1. Install Logisim Evolution 4.0.0 or a compatible newer release.
2. Open `TPU_2x2_Parallel_MAC_Baseline.circ`.
3. Use the Poke tool to enter the four lane operands from `lane_values.csv` on pins with matching labels.
4. Read each decimal output and compare with the expected value.

The sample inputs are:

```text
A = [[1, 2], [3, 4]]
B = [[5, 6], [7, 8]]
C = [[19, 22], [43, 50]]
```

In Tile Lab, **Export Logisim package** creates a ZIP with the `.circ`, matrix values, and mapped lane values for the current 2×2 inputs. It exports a manual test setup; it does not launch or control Logisim.

### Full systolic accelerator status

The 2×2 file has no operand/partial-sum register chain, FSM, RAM/ROM loading, instruction decode, automatic START, or DONE control. Those blocks are needed for a clocked systolic accelerator and are not claimed as implemented. The original upstream repository's 4×4 project remains included separately.

## Original Logisim projects

- [`MMULT_SYSTOLIC.circ`](MMULT_SYSTOLIC.circ): original PE, 4×4 PE mesh, controller, memories, and related circuits.
- [`MMULT_TILING.circ`](MMULT_TILING.circ): original tiled matrix multiplier and controller circuits.
- `EXCEL_SHEETS/`: original matrix converter and instruction tools.

Open `MMULT_SYSTOLIC.circ` in Logisim Evolution and select `MMULT4` or `SYSTOLIC_4X4` to inspect the original circuits. Tile Lab's 4×4/8×8/12×12 runs are behavioral models. The existing 4×4 RAM export supplies memory image files; it does not establish that the hardware program produces the browser output.

## Verification status

- Backend tests check the 2×2 expected result, four-cycle event schedule, input range, and package contents, along with the existing 4×4 and tiled model behavior.
- Logisim Evolution 4.0.0 opened the 2×2 `.circ` file, but the desktop became locked before pin-level entry and output inspection. The circuit output has therefore **not yet been verified in Logisim**.

Run the backend test suite with:

```powershell
python -m unittest discover -s web -v
```

## Changes in this fork

- Added Tile Lab, a local frontend connected to a Python HTTP backend.
- Added editable matrix inputs, playback controls, per-cycle PE activity, MAC counts, and output matrices.
- Added signed 16-bit 4×4 tiled behavioral simulation for 4×4, 8×8, and 12×12 matrices.
- Added a 2×2 mode with unsigned 4-bit inputs, a 9-bit result, and four parallel dot-product lanes.
- Added a downloadable Logisim 2×2 package with mapped lane inputs and expected values for manual checking.
- Added automated tests for the 2×2 example, validation, export package, existing wavefronts, tiling, and overflow.
- Preserved the upstream circuits, spreadsheets, and license with attribution.

## Provenance and license

This working fork is [PremChandraSagarV-colab/tpu-inspired-ai-matrix-multiplication-accelerator](https://github.com/PremChandraSagarV-colab/tpu-inspired-ai-matrix-multiplication-accelerator). The original Logisim projects and spreadsheets came from [Hassaan Khan's repository](https://github.com/h-kxn/tpu-inspired-ai-matrix-multiplication-accelerator). The project is licensed under the MIT License in [`LICENSE`](LICENSE).
