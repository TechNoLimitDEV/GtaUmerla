"""End-to-end check of pipe, swap chain, shader compilation and GPU readback via WARP."""

import os
import subprocess
import sys
import time
from contextlib import nullcontext
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from effects import configure, host_environment

root = Path("rtx").resolve()
packet = b"\x00" + bytes([225, 58, 106, 255]) * (640 * 480)

for preset in (None, "Noir", "Amber", None):
    session = configure(root, preset)
    with session if session else nullcontext() as directory:
        env = host_environment(session)
        env.pop("GTAPROECTOR_VERIFY_NOIR", None)
        if preset == "Noir":
            env["GTAPROECTOR_VERIFY_NOIR"] = "1"
        try:
            with subprocess.Popen(
                [
                    str(root / "Projector.exe"),
                    "640",
                    "480",
                    "1",
                    "0",
                    str(int(bool(preset))),
                    "probe",
                ],
                cwd=root,
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
            ) as process:
                line = process.stdout.readline().strip()
                assert line == b"READY", line
                for index in range(160 if preset else 4):
                    process.stdin.write(packet)
                    process.stdin.flush()
                    line = process.stdout.readline().strip()
                    if line == b"PIXEL_CHANGED":
                        assert preset, "Unprocessed frame corrupted"
                        print(f"Verified {preset} effect after {index + 1} frames")
                        break
                    assert line == b"FRAME 1", line
                    time.sleep(0.025)
                else:
                    assert not preset, f"{preset} did not alter a single sample"
                process.stdin.close()
                assert process.wait(timeout=10) == 0
        finally:
            if directory:
                for log in Path(directory).glob("ReShade*.log"):
                    print(log.read_text(errors="replace")[-3500:])
