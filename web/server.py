"""Local web workbench and cycle-accurate behavioral model for the 4x4 PE array."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from io import BytesIO
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parent
SIZES = {2, 4, 8, 12}
TILE = 4
WORD_BITS = 16
WORD_MODULUS = 1 << WORD_BITS


class InputError(ValueError):
    pass


def signed_word(value: int) -> int:
    """Apply the 16-bit two's-complement wrap used by the datapath registers."""
    value &= WORD_MODULUS - 1
    return value if value < WORD_MODULUS // 2 else value - WORD_MODULUS


def validate_matrix(value: Any, name: str, size: int, *, word_bits: int = WORD_BITS, unsigned: bool = False) -> list[list[int]]:
    if not isinstance(value, list) or len(value) != size:
        raise InputError(f"Matrix {name} must have {size} rows.")
    rows: list[list[int]] = []
    for row_index, row in enumerate(value):
        if not isinstance(row, list) or len(row) != size:
            raise InputError(f"Matrix {name}, row {row_index + 1} must have {size} values.")
        parsed: list[int] = []
        for col_index, item in enumerate(row):
            if isinstance(item, bool) or not isinstance(item, int):
                raise InputError(f"Matrix {name}, cell {row_index + 1},{col_index + 1} must be an integer.")
            low, high = (0, (1 << word_bits) - 1) if unsigned else (-(1 << (word_bits - 1)), (1 << (word_bits - 1)) - 1)
            if not low <= item <= high:
                kind = f"unsigned {word_bits}-bit" if unsigned else f"signed {word_bits}-bit"
                raise InputError(f"Matrix {name}, cell {row_index + 1},{col_index + 1} must fit an {kind} word.")
            parsed.append(item)
        rows.append(parsed)
    return rows


def simulate(a: Any, b: Any) -> dict[str, Any]:
    """Run matrices through a 4x4 systolic MAC array in 4x4 tiles.

    A and B operands enter the array with row/column skew. PE (i,j) consumes
    reduction term k at local cycle k+i+j. Each PE wraps its accumulator to
    signed 16-bit after every MAC, matching the width of the Logisim registers.
    Tiles run in row-major output order, then reduction-tile order.
    """
    if not isinstance(a, list) or not a or not isinstance(a[0], list):
        raise InputError("Matrix A must be a non-empty square matrix.")
    size = len(a)
    if size not in SIZES:
        raise InputError("Choose a supported square size: 2×2, 4×4, 8×8, or 12×12.")
    tile_size = 2 if size == 2 else TILE
    word_bits = WORD_BITS
    unsigned = size == 2
    a = validate_matrix(a, "A", size, word_bits=4 if unsigned else WORD_BITS, unsigned=unsigned)
    b = validate_matrix(b, "B", size, word_bits=4 if unsigned else WORD_BITS, unsigned=unsigned)

    result = [[0 for _ in range(size)] for _ in range(size)]
    timeline: list[dict[str, Any]] = []
    mac_count = 0
    tile_count = 0
    total_cycles = 0

    for tile_row in range(size // tile_size):
        for tile_col in range(size // tile_size):
            for tile_k in range(size // tile_size):
                tile_count += 1
                tile_number = tile_count
                base_cycle = total_cycles
                partial = [[result[tile_row * tile_size + i][tile_col * tile_size + j]
                            for j in range(tile_size)] for i in range(tile_size)]
                block_a = [[a[tile_row * tile_size + i][tile_k * tile_size + k]
                            for k in range(tile_size)] for i in range(tile_size)]
                block_b = [[b[tile_k * tile_size + k][tile_col * tile_size + j]
                            for j in range(tile_size)] for k in range(tile_size)]
                tile_cycles: list[dict[str, Any]] = []

                for local_cycle in range(3 * tile_size - 2):
                    events: list[dict[str, int]] = []
                    for pe_row in range(tile_size):
                        for pe_col in range(tile_size):
                            k = local_cycle - pe_row - pe_col
                            if 0 <= k < tile_size:
                                av = block_a[pe_row][k]
                                bv = block_b[k][pe_col]
                                product = av * bv
                                partial[pe_row][pe_col] = (partial[pe_row][pe_col] + product) if unsigned else signed_word(partial[pe_row][pe_col] + product)
                                events.append({
                                    "row": pe_row,
                                    "col": pe_col,
                                    "k": tile_k * TILE + k,
                                    "a": av,
                                    "b": bv,
                                    "product": product,
                                    "accumulator": partial[pe_row][pe_col],
                                    "outputRow": tile_row * tile_size + pe_row,
                                    "outputCol": tile_col * tile_size + pe_col,
                                })
                    mac_count += len(events)
                    tile_cycles.append({"cycle": base_cycle + local_cycle, "localCycle": local_cycle, "events": events})

                for i in range(tile_size):
                    for j in range(tile_size):
                        result[tile_row * tile_size + i][tile_col * tile_size + j] = partial[i][j]

                timeline.append({
                    "tile": tile_number,
                    "tileRow": tile_row,
                    "tileCol": tile_col,
                    "reductionTile": tile_k,
                    "cycles": tile_cycles,
                })
                total_cycles += 3 * tile_size - 2

    overflow_possible = max((sum(abs(x) * abs(y) for x, y in zip(a_row, b_col))
                             for a_row in a for b_col in zip(*b)), default=0) > 32767
    return {
        "size": size,
        "tileSize": tile_size,
        "result": result,
        "timeline": timeline,
        "cycles": total_cycles,
        "macCount": mac_count,
        "tileCount": tile_count,
        "wordBits": word_bits,
        "overflowPossible": overflow_possible,
        "mode": "2×2 clocked systolic mesh (four registered PEs)" if size == 2 else ("single systolic tile" if size == TILE else "tiled 4×4 systolic array"),
        "a": a,
        "b": b,
    }


def logisim_image(values: list[list[int]]) -> str:
    """Encode a 4x4 signed matrix as a Logisim v2.0 raw 16-bit memory image."""
    rows = validate_matrix(values, "matrix", TILE)
    words = [f"{value & (WORD_MODULUS - 1):04X}" for row in rows for value in row]
    return "v2.0 raw\n" + " ".join(words) + "\n"


def logisim_package(a: Any, b: Any) -> bytes:
    """Build operand RAM images plus the 4x4 instruction sequence from the source workbook."""
    a = validate_matrix(a, "A", TILE)
    b = validate_matrix(b, "B", TILE)
    archive = BytesIO()
    with ZipFile(archive, "w", ZIP_DEFLATED) as bundle:
        bundle.writestr("RAM_A.hex", logisim_image(a))
        bundle.writestr("RAM_B.hex", logisim_image(b))
        bundle.writestr("INSTRUCTION_RAM.hex", "v2.0 raw\n1000 2000 3000 4000\n")
        bundle.writestr(
            "LOAD_IN_LOGISIM.txt",
            "Tile Lab 4x4 Logisim RAM images\n\n"
            "These are native Logisim v2.0 raw 16-bit memory images.\n"
            "Open MMULT_SYSTOLIC.circ and select SYSTOLIC_4X4. For each labeled RAM,\n"
            "right-click the memory, choose Load Image, and select its matching file:\n"
            "RAM_A.hex -> RAM_A; RAM_B.hex -> RAM_B; INSTRUCTION_RAM.hex -> INSTRUCTION_RAM.\n\n"
            "The instruction words are the 4x4 sequence listed by the repository's\n"
            "INSTRUCTION_RAM_GENERATOR.xlsx. Enable Auto-Tick to run the circuit.\n"
            "The browser's cycle visualization remains a behavioral model; inspect the\n"
            "Logisim output memories to verify the gate-level result independently.\n",
        )
    return archive.getvalue()


def logisim_2x2_package(a: Any, b: Any) -> bytes:
    """Bundle the clocked 2x2 PE mesh with matrices and its sequential test vector."""
    a = validate_matrix(a, "A", 2, word_bits=4, unsigned=True)
    b = validate_matrix(b, "B", 2, word_bits=4, unsigned=True)
    archive = BytesIO()
    with ZipFile(archive, "w", ZIP_DEFLATED) as bundle:
        bundle.write(ROOT.parent / "TPU_2x2_Clocked_Systolic.circ", "TPU_2x2_Clocked_Systolic.circ")
        bundle.writestr("matrix_inputs.csv", "matrix,cell,value\n" + "".join(
            f"{matrix},{r + 1}{c + 1},{values[r][c]}\n"
            for matrix, values in (("A", a), ("B", b)) for r in range(2) for c in range(2)
        ))
        vector, _ = clocked_logisim_test_vector(a, b)
        bundle.writestr("clocked_2x2_test_vector.txt", vector)
        bundle.writestr("RUN_CLOCKED_2x2.txt", (
            "Clocked 2x2 systolic PE mesh\n\n"
            "Open TPU_2x2_Clocked_Systolic.circ in Logisim Evolution 5.1.\n"
            "The top-level circuit has matrix injection pins A1, A2, B1, and B2;\n"
            "four WE and CLK controls; and outputs C11, C12, C21, and C22.\n"
            "A advances to the right and B advances down through registered PEs.\n"
            "Run this file with Java 21 and Logisim Evolution 5.1:\n"
            "java -jar logisim-evolution-5.1.0-all.jar --test-vector SYSTOLIC2X2_CLOCKED clocked_2x2_test_vector.txt TPU_2x2_Clocked_Systolic.circ\n"
            "All eight rows should pass. The Tile Lab Verify in Logisim action runs\n"
            "the same sequential vector against the selected matrix values.\n"
        ))
    return archive.getvalue()


def find_logisim() -> str | None:
    """Find Logisim Evolution CLI configured by the user or installed locally."""
    configured = os.environ.get("TILE_LAB_LOGISIM_EXE")
    candidates = [configured] if configured else []
    candidates.extend((
        str(ROOT.parent.parent / "logisim-app" / "logisim-evolution" / "logisim-evolution.exe"),
        shutil.which("logisim-evolution.exe") or "",
        shutil.which("logisim-evolution") or "",
    ))
    return next((candidate for candidate in candidates if candidate and Path(candidate).is_file()), None)


def logisim_test_vector(a: list[list[int]], b: list[list[int]]) -> tuple[str, list[list[int]]]:
    """Build a native Logisim test vector for the four labeled 2x2 MAC lanes."""
    a = validate_matrix(a, "A", 2, word_bits=4, unsigned=True)
    b = validate_matrix(b, "B", 2, word_bits=4, unsigned=True)
    result = [[sum(a[i][k] * b[k][j] for k in range(2)) for j in range(2)] for i in range(2)]
    inputs = [a[0][0], b[0][0], a[0][1], b[1][0],
              a[0][0], b[0][1], a[0][1], b[1][1],
              a[1][0], b[0][0], a[1][1], b[1][0],
              a[1][0], b[0][1], a[1][1], b[1][1]]
    input_names = [
        "C11_A11", "C11_B11", "C11_A12", "C11_B21",
        "C12_A11", "C12_B12", "C12_A12", "C12_B22",
        "C21_A21", "C21_B11", "C21_A22", "C21_B21",
        "C22_A21", "C22_B12", "C22_A22", "C22_B22",
    ]
    output_names = ["C11", "C12", "C21", "C22"]
    header = " ".join([*(f"{name}[4]" for name in input_names), *(f"{name}[9]" for name in output_names)])
    expected = [result[0][0], result[0][1], result[1][0], result[1][1]]
    return f"# Tile Lab 2x2 Logisim hardware check\n{header}\n{' '.join(map(str, inputs + expected))}\n", result


def clocked_logisim_test_vector(a: Any, b: Any) -> tuple[str, list[list[int]]]:
    """Build a four-beat, eight-vector wavefront test for the real registered 2x2 mesh."""
    a = validate_matrix(a, "A", 2, word_bits=4, unsigned=True)
    b = validate_matrix(b, "B", 2, word_bits=4, unsigned=True)
    result = [[sum(a[r][k] * b[k][col] for k in range(2)) for col in range(2)] for r in range(2)]
    names = ["A1", "A2", "B1", "B2", "WE11", "WE12", "WE21", "WE22",
             "CLK11", "CLK12", "CLK21", "CLK22", "C11", "C12", "C21", "C22"]
    widths = [16] * 4 + [1] * 8 + [16] * 4
    header = " ".join(f"{name}[{width}]" for name, width in zip(names, widths))
    accum = [[0, 0], [0, 0]]
    rows: list[list[int]] = []
    sequence = 1
    for beat in range(4):
        # Row A enters from the left; row 2 is skewed by one beat. Column B
        # enters from above; column 2 is skewed by one beat as well.
        a1 = a[0][beat] if beat < 2 else 0
        a2 = a[1][beat - 1] if 1 <= beat <= 2 else 0
        b1 = b[beat][0] if beat < 2 else 0
        b2 = b[beat - 1][1] if 1 <= beat <= 2 else 0
        operands = [a1, a2, b1, b2, 1, 1, 1, 1]
        # A low phase lets the input buses settle. The rising edge then
        # clocks all four PE accumulators and both forwarding registers.
        prior = [accum[0][0], accum[0][1], accum[1][0], accum[1][1]]
        rows.append([*operands, 0, 0, 0, 0, *prior, 1, sequence]); sequence += 1
        for row in range(2):
            for col in range(2):
                k = beat - row - col
                if 0 <= k < 2:
                    accum[row][col] += a[row][k] * b[k][col]
        observed = [accum[0][0], accum[0][1], accum[1][0], accum[1][1]]
        rows.append([*operands, 1, 1, 1, 1, *observed, 1, sequence]); sequence += 1
    vector = "# Clocked 2x2 systolic wavefront; matrices enter with one-beat row/column skew.\n"
    vector += header + " <set> <seq>\n" + "\n".join(" ".join(map(str, row)) for row in rows) + "\n"
    return vector, result


def find_clocked_logisim_runner() -> list[str] | None:
    """Find a Java 21 + Logisim 5.1 runner, which supports sequential test vectors."""
    java_env = os.environ.get("TILE_LAB_LOGISIM_JAVA")
    jar_env = os.environ.get("TILE_LAB_LOGISIM_JAR")
    local = ROOT.parent.parent / "logisim-app"
    java_candidates: list[Path] = []
    if java_env:
        configured_java = Path(java_env)
        if configured_java.is_file():
            java_candidates.append(configured_java)
        else:
            resolved_java = shutil.which(java_env)
            if resolved_java:
                java_candidates.append(Path(resolved_java))
    java_candidates.extend((
        local / "temurin-jre-21" / "jdk-21.0.13.1+2-jre" / "bin" / "java.exe",
        Path(shutil.which("java") or "__missing_java__"),
    ))
    jar_candidates = [Path(jar_env)] if jar_env else []
    jar_candidates.extend((local / "logisim-evolution-5.1.0-all.jar", ROOT.parent / "logisim-evolution-5.1.0-all.jar"))
    java = next((str(path) for path in java_candidates if path.is_file()), None)
    jar = next((str(path) for path in jar_candidates if path.is_file()), None)
    return [java, "-jar", jar] if java and jar else None


def verify_logisim_2x2(a: Any, b: Any) -> dict[str, Any]:
    """Run all clock phases through the actual 2x2 registered PE mesh."""
    a = validate_matrix(a, "A", 2, word_bits=4, unsigned=True)
    b = validate_matrix(b, "B", 2, word_bits=4, unsigned=True)
    runner = find_clocked_logisim_runner()
    if runner is None:
        raise InputError("The clocked circuit check needs Java 21 and Logisim Evolution 5.1. Set TILE_LAB_LOGISIM_JAVA and TILE_LAB_LOGISIM_JAR, then restart Tile Lab.")
    circuit = ROOT.parent / "TPU_2x2_Clocked_Systolic.circ"
    if not circuit.is_file():
        raise InputError("The clocked 2×2 Logisim circuit file is missing from the project folder.")
    vector, expected = clocked_logisim_test_vector(a, b)
    with tempfile.TemporaryDirectory(prefix="tile-lab-logisim-") as temporary:
        vector_path = Path(temporary) / "matrix_test.txt"
        vector_path.write_text(vector, encoding="ascii")
        try:
            completed = subprocess.run(
                [*runner, "--test-vector", "SYSTOLIC2X2_CLOCKED", str(vector_path), str(circuit)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise InputError("Logisim's hardware check timed out after 60 seconds.") from exc
        report = (completed.stdout + "\n" + completed.stderr).strip()
        passed = completed.returncode == 0 and "Passed: 8, Failed: 0" in report
        return {
            "passed": passed,
            "result": expected,
            "commandExitCode": completed.returncode,
            "report": report[-3000:],
            "simulator": "Logisim Evolution 5.1 sequential test-vector runner",
        }


class Handler(BaseHTTPRequestHandler):
    server_version = "TileLab/1.0"

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/api/health":
            return self._json(200, {"ok": True, "sizes": sorted(SIZES), "tileSize": TILE,
                                    "logisimAvailable": find_logisim() is not None,
                                    "clockedLogisimAvailable": find_clocked_logisim_runner() is not None})
        if self.path != "/" and self.path != "/index.html":
            return self._json(404, {"error": "Not found"})
        payload = (ROOT / "index.html").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self) -> None:  # noqa: N802
        if self.path == "/api/logisim-verify":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 2 or length > 16_000:
                    raise InputError("Request body is empty or too large.")
                body = json.loads(self.rfile.read(length))
                result = verify_logisim_2x2(body.get("a"), body.get("b"))
                return self._json(200 if result["passed"] else 422, result)
            except (InputError, json.JSONDecodeError, AttributeError, TypeError) as exc:
                return self._json(400, {"error": str(exc) or "Invalid matrix input."})
        if self.path == "/api/logisim-export":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 2 or length > 16_000:
                    raise InputError("Request body is empty or too large.")
                body = json.loads(self.rfile.read(length))
                size = len(body.get("a", [])) if isinstance(body.get("a"), list) else 0
                if size == 2:
                    payload = logisim_2x2_package(body.get("a"), body.get("b"))
                else:
                    payload = logisim_package(body.get("a"), body.get("b"))
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                filename = "tile-lab-logisim-2x2.zip" if size == 2 else "tile-lab-logisim-4x4.zip"
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(payload)
            except (InputError, json.JSONDecodeError, AttributeError, TypeError) as exc:
                self._json(400, {"error": str(exc) or "Invalid matrix input."})
            return
        if self.path != "/api/simulate":
            return self._json(404, {"error": "Not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 2 or length > 128_000:
                raise InputError("Request body is empty or too large.")
            body = json.loads(self.rfile.read(length))
            run = simulate(body.get("a"), body.get("b"))
            self._json(200, run)
        except (InputError, json.JSONDecodeError, AttributeError, TypeError) as exc:
            self._json(400, {"error": str(exc) or "Invalid simulation request."})

    def _json(self, status: int, value: dict[str, Any]) -> None:
        payload = json.dumps(value, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, _format: str, *_args: Any) -> None:
        print(f"[{self.log_date_time_string()}] {_args[0] if _args else ''}")


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    print(f"Tile Lab is ready at http://{host}:{port}")
    print("Press Ctrl+C to stop the local server.")
    with ThreadingHTTPServer((host, port), Handler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
