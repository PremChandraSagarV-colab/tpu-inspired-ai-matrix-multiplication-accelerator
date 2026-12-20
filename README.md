# TPU-Inspired Matrix Multiplier and Tile Lab

Tile Lab is a local browser workbench connected to a Python backend. In 2×2 mode, entered matrix values drive a native test vector for a real clocked Logisim systolic mesh. The frontend also animates the corresponding wavefront and reports the result. The repository preserves the original 4×4 Logisim projects and includes 4×4, 8×8, and 12×12 behavioral models.

## Run Tile Lab on Windows

1. Install Python 3.10 or newer.
2. Double-click `start_tile_lab.cmd`, or run `python web/server.py` in this folder.
3. Open [http://127.0.0.1:8000](http://127.0.0.1:8000).
4. Choose 2×2, enter unsigned values 0–15 in A and B, and select **Run simulation**. The backend returns C and its four-cycle PE schedule. Use **Verify in Logisim** to run the selected matrices through the actual clocked circuit.

The server uses Python's standard library and binds to loopback. Matrix data stays on this machine.

## Deploy the frontend and backend

The browser UI and JSON API are served by the same Python process, so they deploy together at one HTTPS origin. The Render Blueprint in [`render.yaml`](render.yaml) builds a Docker image with Python, Java 21, and the checksum-pinned Logisim Evolution 5.1 runner. This keeps the native clocked circuit verification available after deployment as well as the matrix simulation API.

1. Open [Render's Blueprint dashboard](https://dashboard.render.com/blueprints) and choose **New Blueprint Instance**.
2. Connect the GitHub repository `PremChandraSagarV-colab/tpu-inspired-ai-matrix-multiplication-accelerator`, select `main`, and review the single free web service named `tile-lab-accelerator`.
3. Deploy the Blueprint. Render will build the container and provide the public `onrender.com` URL for both the UI and `/api/*` endpoints.
4. Check `/api/health`; both `ok` and `clockedLogisimAvailable` should be `true`. The **Verify in Logisim** button then uses the hosted Java/Logisim batch runner.

The free Render service is suitable for a demo and sleeps after 15 minutes without traffic; the first request after sleep can take about a minute to wake it. See [Render free service limits](https://render.com/docs/free). The repo must be authorized in the user's Render/GitHub connection before Render can create the service.

## Clocked 2×2 systolic circuit

[`TPU_2x2_Clocked_Systolic.circ`](TPU_2x2_Clocked_Systolic.circ) contains a PE and a top-level four-PE 2×2 mesh. Each PE has registered A and B forwarding, a multiplier, an accumulator adder/register, a write enable, and a clock. A moves right between columns; B moves down between rows. Each clock edge updates the accumulator and forwards operands for the next PE.

The mesh top level exposes A1 and A2 injection pins at the left edge, B1 and B2 at the top edge, per-PE WE/CLK pins, and C11/C12/C21/C22 outputs. Tile Lab restricts the injection values to unsigned 4-bit values 0–15; the PE datapath and output ports are 16-bit. A maximum 2×2 dot product is 450, so all supported inputs fit without accumulator overflow.

For A = `[[1, 2], [3, 4]]` and B = `[[5, 6], [7, 8]]`, the backend creates an eight-row sequential Logisim vector. It skews row 2 and column 2 by one input beat, alternates low and rising clock phases, drains the wavefront, and checks all four outputs:

```text
C = [[19, 22], [43, 50]]
```

**Verify in Logisim** runs the current matrices through Logisim Evolution 5.1's sequential test-vector runner. All eight vector rows must pass. This checks the actual `.circ` and its clocked forwarding and accumulation, rather than only comparing a browser formula with an expected answer.

### Run the circuit manually

Install Java 21 and Logisim Evolution 5.1, then open the `.circ` file. The repository includes [`clocked_2x2_test_vector.txt`](clocked_2x2_test_vector.txt), which passes all eight sequential rows for the sample matrices. From the project folder, run:

```powershell
java -jar logisim-evolution-5.1.0-all.jar --test-vector SYSTOLIC2X2_CLOCKED clocked_2x2_test_vector.txt TPU_2x2_Clocked_Systolic.circ
```

The server searches for a compatible Java/JAR pair in `../logisim-app`. For a different installation, set `TILE_LAB_LOGISIM_JAVA` and `TILE_LAB_LOGISIM_JAR` before launching `web/server.py`. Logisim Evolution 4.0's test-vector parser does not support the sequential `<set>/<seq>` rows used by this circuit.

**Export Logisim package** creates a ZIP containing the clocked circuit, entered matrix values, generated sequential vector, and run instructions. For 4×4, it still exports the original RAM images and instruction file.

## Frontend and backend path

1. `web/index.html` collects and validates matrix entries in the browser.
2. `POST /api/simulate` sends A and B to `web/server.py`. The backend validates dimensions and ranges, computes C, and returns per-cycle PE events (operands, product, accumulator, PE coordinate, and output cell).
3. The browser animates those events, updates the cycle scrubber and MAC counters, and renders C.
4. `POST /api/logisim-verify` creates the skewed 2×2 sequential vector from the current matrices, starts the Logisim batch runner on `TPU_2x2_Clocked_Systolic.circ`, and reports whether all eight rows pass.
5. `POST /api/logisim-export` packages the clocked 2×2 circuit and vector, or the original 4×4 RAM images.

The 2×2 backend schedule and the circuit use the same systolic relation: PE `(i,j)` consumes reduction term `k` on cycle `k+i+j`. The actual native verification is independent of the JavaScript animation.

## Larger models and original projects

The 4×4, 8×8, and 12×12 web modes are Python behavioral models. They reuse a 4×4 schedule tile and do not claim that their larger matrices are driven through Logisim. The upstream project files remain available:

- [`MMULT_SYSTOLIC.circ`](MMULT_SYSTOLIC.circ): original PE, 4×4 PE mesh, controller, and memory circuits.
- [`MMULT_TILING.circ`](MMULT_TILING.circ): original tiled multiplier and controller circuits.
- `EXCEL_SHEETS/`: matrix converter and instruction tools.

## Verification

Run the backend tests with:

```powershell
python -m unittest discover -s web -v
```

The suite checks input handling, cycle schedules, export contents, 4×4/tiled behavioral results, and (when Java 21 and Logisim 5.1 are available) the actual clocked 2×2 circuit against both the sample and maximum 4-bit inputs.

## What this fork adds

- A polished local matrix-entry and cycle-inspection frontend with an HTTP backend.
- A four-PE registered 2×2 systolic Logisim circuit with horizontal A forwarding and vertical B forwarding.
- A native sequential test-vector generator and live Logisim verification from the current browser inputs.
- A portable Logisim export bundle for the 2×2 circuit and matrix values.
- 4×4, 8×8, and 12×12 Python tile-reuse models, preserving the original project spreadsheets and Logisim files.
- Documentation for the circuit datapath, bit widths, wavefront timing, backend route, tests, and the boundary between verified 2×2 hardware and larger behavioral models.

## Provenance and license

This working fork is [PremChandraSagarV-colab/tpu-inspired-ai-matrix-multiplication-accelerator](https://github.com/PremChandraSagarV-colab/tpu-inspired-ai-matrix-multiplication-accelerator). The original Logisim projects and spreadsheets came from [Hassaan Khan's repository](https://github.com/h-kxn/tpu-inspired-ai-matrix-multiplication-accelerator). The project is licensed under the MIT License in [`LICENSE`](LICENSE).
