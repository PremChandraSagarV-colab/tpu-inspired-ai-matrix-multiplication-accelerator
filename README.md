# TPU-Inspired Matrix Multiplier

A learning project for matrix multiplication hardware. It combines the original Logisim Evolution circuits with **Tile Lab**, a local web workbench that accepts matrices, runs a 16-bit systolic-array behavioral simulation, and shows every clock cycle and multiply-accumulate operation.

> Tile Lab's animation and output table are a cycle-by-cycle behavioral model of the repository's 4×4 processing-element (PE) datapath. It does not drive Logisim's clock or read its output memory. For 4×4 inputs, **Export Logisim RAM images** creates files for the actual operand and instruction memories so you can run the included circuit in Logisim Evolution.

## Run Tile Lab on Windows

1. Install Python 3.10 or newer if it is not already installed.
2. Double-click [`start_tile_lab.cmd`](start_tile_lab.cmd), or run these commands from this folder:

   ```powershell
   python web/server.py
   ```

3. Open [http://127.0.0.1:8000](http://127.0.0.1:8000).
4. Edit matrices A and B, choose 4×4, 8×8, or 12×12, then choose **Run simulation**. Use the cycle slider, arrows, or Play to inspect the wavefront.

The server uses only Python's standard library. It listens on the local loopback interface and sends no matrix data to a remote service.

## What Tile Lab shows

- **Inputs:** editable signed 16-bit matrix values.
- **4×4 systolic tile:** sixteen PE cells, each performing a multiply-accumulate (MAC).
- **Clock trace:** staggered operands meet at each PE at local cycle `k + row + column`.
- **Tiled runs:** 8×8 and 12×12 matrices are split into 4×4 blocks. Each output block runs once for each reduction block.
- **Output memory:** the computed C matrix.
- **Word behavior:** products are accumulated with signed 16-bit two's-complement wrap, matching the datapath register width.

The web model uses row-major tile order. For a matrix side of `N`, the operation performs `N³` MACs. One 4×4 tile needs 10 cycles (fill, compute, drain). For larger sizes, a tile run is repeated for each output and reduction tile.

The GitHub Actions workflow runs the simulator tests on Python 3.10, 3.11, and 3.12 for pushes and pull requests.

## Original Logisim Evolution circuits

The repository includes both architectures from the original project:

- [`MMULT_SYSTOLIC.circ`](MMULT_SYSTOLIC.circ): PE, 4×4 PE mesh, controller, RAMs, instruction memory and related circuits.
- [`MMULT_TILING.circ`](MMULT_TILING.circ): tiled matrix multiplier and controller circuits.

Open `MMULT_SYSTOLIC.circ` in [Logisim Evolution](https://github.com/logisim-evolution/logisim-evolution/releases). Select `MMULT4` to inspect the 4×4 PE mesh, or `SYSTOLIC_4X4` to inspect the controller and memories. For a 4×4 web input, click **Export Logisim RAM images**, extract the ZIP, and right-click each of `RAM_A`, `RAM_B`, and `INSTRUCTION_RAM` to choose **Load Image** and load its matching `.hex` file. Then choose **Simulate → Auto-Tick Enabled**. The instruction image contains the source workbook's 4×4 sequence: `1000 2000 3000 4000`.

![Complete circuit](DOCS/complete_circuit.png)

![Processing element](DOCS/PE.png)

![Systolic array](DOCS/systolic.png)

![Example output RAM](DOCS/output.png)

## Project layout

```text
web/
  index.html          Local interactive interface
  server.py           HTTP API and cycle-by-cycle systolic model
  test_server.py      Model and API validation tests
docs/
  architecture.md     Datapath, cycle schedule, and model details
MMULT_SYSTOLIC.circ   Original systolic Logisim project
MMULT_TILING.circ     Original tiled Logisim project
EXCEL_SHEETS/         Original matrix and instruction tools
DOCS/                 Original project circuit screenshots
start_tile_lab.cmd    Windows launcher
```

## Test the model

```powershell
python -m unittest discover -s web -v
```

Tests check the known 4×4 product, wavefront activity and cycle count, 8×8/12×12 tiled results, signed overflow behavior, and input validation.

## Manual Logisim workflow

1. Open `EXCEL_SHEETS/MATRIX_CONVERTER.xlsx` to prepare matrix words.
2. Load the generated values into the A and B RAMs in Logisim.
3. Use `EXCEL_SHEETS/INSTRUCTION_RAM_GENERATOR.xlsx` to prepare instruction words for the circuit's instruction RAM.
4. Enable **Simulate → Ticks Enabled** and **Simulate → Auto-Tick Enabled**.
5. Inspect the output RAM after the instruction sequence completes.

The spreadsheets remain useful for exploring the original circuit. Tile Lab offers a simpler way to enter inputs and watch the 4×4 MAC wavefront.

## Improvements in this fork

- Added a local web workbench with editable matrix inputs and a Python simulation API.
- Added a cycle-by-cycle view of all 16 PEs, MAC activity, and the output matrix.
- Added 4×4, 8×8, and 12×12 tiled behavioral runs with explicit 16-bit accumulator semantics.
- Added automated verification for known products, tiled results, overflow, and invalid inputs.
- Added GitHub Actions checks across three Python versions.
- Reworked the README and added an architecture guide and one-click Windows launcher.

## Provenance and license

This working fork is [PremChandraSagarV-colab/tpu-inspired-ai-matrix-multiplication-accelerator](https://github.com/PremChandraSagarV-colab/tpu-inspired-ai-matrix-multiplication-accelerator). The Logisim circuits and spreadsheets originated in [h-kxn/tpu-inspired-ai-matrix-multiplication-accelerator](https://github.com/h-kxn/tpu-inspired-ai-matrix-multiplication-accelerator). Existing project content is licensed under the MIT License in [`LICENSE`](LICENSE).
