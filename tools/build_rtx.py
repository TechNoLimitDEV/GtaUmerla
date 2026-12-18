"""Build from an x64 MSVC developer prompt. Never install components into games."""

import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SDK = (
    "https://github.com/NVIDIA-RTX/Streamline/releases/download/v2.14.1/streamline-sdk-v2.14.1.zip",
    "92c4d954631a1710da86ca3fa8d5034f2b9503838c95fc4ae977ae149319781b",
)
MFG = (
    "https://github.com/dashdogy/MFG-Unlocker/releases/download/v1.7.3/MFGUnlocker-v1.7.3.zip",
    "004a22747fd00aa0ea906b5d9a6f2f7ef35578631b7f3849da73cba811cd1222",
)
BINARIES = (
    "sl.interposer.dll",
    "sl.common.dll",
    "sl.dlss_g.dll",
    "sl.reflex.dll",
    "sl.pcl.dll",
    "nvngx_dlssg.dll",
    "nvngx_dlss.license.txt",
    "reflex.license.txt",
)


def download(source, directory):
    url, expected = source
    path = directory / url.rsplit("/", 1)[1]
    digest = hashlib.sha256()
    with urlopen(url, timeout=120) as response, path.open("wb") as out:
        for chunk in iter(lambda: response.read(1024 * 1024), b""):
            digest.update(chunk)
            out.write(chunk)
    if digest.hexdigest() != expected:
        raise ValueError(f"SHA-256 mismatch for {path.name}")
    return path


def build():
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        out = work / "rtx"
        out.mkdir()
        headers = work / "include"
        headers.mkdir()
        with ZipFile(download(SDK, work)) as archive:
            roots = [
                n[: -len("include/sl.h")]
                for n in archive.namelist()
                if n.endswith("include/sl.h")
            ]
            (root,) = roots
            for name in archive.namelist():
                if name.startswith(root + "include/") and name.endswith(".h"):
                    (headers / Path(name).name).write_bytes(archive.read(name))
            for name in BINARIES:
                (out / name).write_bytes(archive.read(root + "bin/x64/" + name))
            for name in ("license.txt", "3rd-party-licenses.md"):
                (out / name).write_bytes(archive.read(root + name))
        with ZipFile(download(MFG, work)) as archive:
            (out / "MFGUnlocker.dll").write_bytes(archive.read("MFGUnlocker.dll"))
        for name in ("MFG-LICENSE.txt", "MFG-NOTICE.md"):
            shutil.copyfile(ROOT / "native" / name, out / name)
        subprocess.run(
            [
                "cl",
                "/nologo",
                "/std:c++17",
                "/EHsc",
                "/O2",
                "/MT",
                "/I",
                str(headers),
                str(ROOT / "native/rtx_presenter.cpp"),
                "/Fertx\\Projector.exe",
                "/link",
                "user32.lib",
                "ole32.lib",
                "uuid.lib",
                "d3d11.lib",
            ],
            cwd=work,
            check=True,
        )
        shutil.copytree(out, ROOT / "rtx", dirs_exist_ok=True)


if __name__ == "__main__":
    build()
