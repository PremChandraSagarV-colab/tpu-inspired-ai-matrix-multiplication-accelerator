"""Local web workbench and cycle-accurate behavioral model for the 4x4 PE array."""

from __future__ import annotations

import json
from io import BytesIO
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parent
SIZES = {4, 8, 12}
TILE = 4
WORD_BITS = 16
WORD_MODULUS = 1 << WORD_BITS


class InputError(ValueError):
    pass


def signed_word(value: int) -> int:
    """Apply the 16-bit two's-complement wrap used by the datapath registers."""
    value &= WORD_MODULUS - 1
    return value if value < WORD_MODULUS // 2 else value - WORD_MODULUS


def validate_matrix(value: Any, name: str, size: int) -> list[list[int]]:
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
            if not -32768 <= item <= 32767:
                raise InputError(f"Matrix {name}, cell {row_index + 1},{col_index + 1} must fit a signed 16-bit word.")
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
        raise InputError("Choose a supported square size: 4×4, 8×8, or 12×12.")
    a = validate_matrix(a, "A", size)
    b = validate_matrix(b, "B", size)

    result = [[0 for _ in range(size)] for _ in range(size)]
    timeline: list[dict[str, Any]] = []
    mac_count = 0
    tile_count = 0
    total_cycles = 0

    for tile_row in range(size // TILE):
        for tile_col in range(size // TILE):
            for tile_k in range(size // TILE):
                tile_count += 1
                tile_number = tile_count
                base_cycle = total_cycles
                partial = [[result[tile_row * TILE + i][tile_col * TILE + j]
                            for j in range(TILE)] for i in range(TILE)]
                block_a = [[a[tile_row * TILE + i][tile_k * TILE + k]
                            for k in range(TILE)] for i in range(TILE)]
                block_b = [[b[tile_k * TILE + k][tile_col * TILE + j]
                            for j in range(TILE)] for k in range(TILE)]
                tile_cycles: list[dict[str, Any]] = []

                for local_cycle in range(3 * TILE - 2):
                    events: list[dict[str, int]] = []
                    for pe_row in range(TILE):
                        for pe_col in range(TILE):
                            k = local_cycle - pe_row - pe_col
                            if 0 <= k < TILE:
                                av = block_a[pe_row][k]
                                bv = block_b[k][pe_col]
                                product = av * bv
                                partial[pe_row][pe_col] = signed_word(partial[pe_row][pe_col] + product)
                                events.append({
                                    "row": pe_row,
                                    "col": pe_col,
                                    "k": tile_k * TILE + k,
                                    "a": av,
                                    "b": bv,
                                    "product": product,
                                    "accumulator": partial[pe_row][pe_col],
                                    "outputRow": tile_row * TILE + pe_row,
                                    "outputCol": tile_col * TILE + pe_col,
                                })
                    mac_count += len(events)
                    tile_cycles.append({"cycle": base_cycle + local_cycle, "localCycle": local_cycle, "events": events})

                for i in range(TILE):
                    for j in range(TILE):
                        result[tile_row * TILE + i][tile_col * TILE + j] = partial[i][j]

                timeline.append({
                    "tile": tile_number,
                    "tileRow": tile_row,
                    "tileCol": tile_col,
                    "reductionTile": tile_k,
                    "cycles": tile_cycles,
                })
                total_cycles += 3 * TILE - 2

    overflow_possible = max((sum(abs(x) * abs(y) for x, y in zip(a_row, b_col))
                             for a_row in a for b_col in zip(*b)), default=0) > 32767
    return {
        "size": size,
        "tileSize": TILE,
        "result": result,
        "timeline": timeline,
        "cycles": total_cycles,
        "macCount": mac_count,
        "tileCount": tile_count,
        "wordBits": WORD_BITS,
        "overflowPossible": overflow_possible,
        "mode": "single systolic tile" if size == TILE else "tiled 4×4 systolic array",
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


class Handler(BaseHTTPRequestHandler):
    server_version = "TileLab/1.0"

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/api/health":
            return self._json(200, {"ok": True, "sizes": sorted(SIZES), "tileSize": TILE})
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
        if self.path == "/api/logisim-export":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 2 or length > 16_000:
                    raise InputError("Request body is empty or too large.")
                body = json.loads(self.rfile.read(length))
                payload = logisim_package(body.get("a"), body.get("b"))
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Disposition", 'attachment; filename="tile-lab-logisim-4x4.zip"')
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
    host = "127.0.0.1"
    port = 8000
    print(f"Tile Lab is ready at http://{host}:{port}")
    print("Press Ctrl+C to stop the local server.")
    with ThreadingHTTPServer((host, port), Handler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
