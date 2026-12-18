"""End-to-end check of pipe, swap chain, shader compilation and GPU readback via WARP."""

import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from effects import configure

root = Path("rtx").resolve()
configure(root, "Noir")
packet = b"\x00" + bytes([225, 58, 106, 255]) * (640 * 480)
try:
    for enabled in (False, True):
        with subprocess.Popen(
            [
                str(root / "Projector.exe"),
                "640",
                "480",
                "1",
                "0",
                str(int(enabled)),
                "probe",
            ],
            cwd=root,
            env=dict(os.environ, GTAPROECTOR_VERIFY_NOIR="1") if enabled else None,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        ) as p:
            line = p.stdout.readline().strip()
            assert line == b"READY", line
            for i in range(300 if enabled else 4):
                p.stdin.write(packet)
                p.stdin.flush()
                line = p.stdout.readline().strip()
                if line == b"PIXEL_CHANGED":
                    assert enabled, "Unprocessed frame corrupted"
                    print("Verified ReShade pixel change after", i + 1, "frames")
                    break
                assert line == b"FRAME 1", line
                time.sleep(0.025)
            else:
                assert not enabled, "Shader did not alter a single sample"
            p.stdin.close()
            assert p.wait(timeout=10) == 0
finally:
    for log in root.glob("ReShade*.log"):
        print(log.read_text(errors="replace")[-3500:])
        log.unlink()
    for file in ("ReShade.ini", "Active.ini"):
        (root / file).unlink(missing_ok=True)
