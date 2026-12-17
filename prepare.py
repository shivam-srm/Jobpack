"""Check the exact interpreter that will run JobPack and repair only its local venv."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROBE = """
from importlib.metadata import version
from pathlib import Path
from lxml import html
from PIL import Image
import pypdfium2
for line in Path("requirements.txt").read_text(encoding="utf-8").splitlines():
    package, expected = line.split("==")
    if version(package) != expected:
        raise RuntimeError(f"{package} needs version {expected}")
"""


def run(*args, quiet=False):
    return subprocess.run(
        [sys.executable, "-I", *args],
        cwd=ROOT,
        check=False,
        capture_output=quiet,
        text=True,
        errors="replace",
    )


def main():
    if (
        Path(sys.prefix).resolve() != (ROOT / ".venv").resolve()
        or sys.prefix == sys.base_prefix
    ):
        sys.exit("Run Start.cmd from the extracted JobPack folder.")
    check = run("-c", PROBE, quiet=True)
    if check.returncode == 0:
        return
    print(
        check.stderr.strip().splitlines()[-1]
        if check.stderr.strip()
        else "Package check failed."
    )
    offline = (ROOT / "wheels").is_dir()
    source = ["--no-index", "--find-links", "wheels"] if offline else []
    print(
        "Installing JobPack packages from "
        + ("local wheels..." if offline else "PyPI..."),
        flush=True,
    )
    needs_pip = run("-m", "pip", "--version", quiet=True).returncode != 0
    if needs_pip and run("-m", "ensurepip", "--upgrade").returncode:
        sys.exit("Could not initialize pip. Repair your Python 3.12 x64 installation.")
    install = run(
        "-m",
        "pip",
        "--isolated",
        "--disable-pip-version-check",
        "install",
        *source,
        "--only-binary=:all:",
        "--force-reinstall",
        "-r",
        "requirements.txt",
    )
    if install.returncode:
        sys.exit(
            "Repair failed. Check the extracted wheels folder or your connection to PyPI for a source installation."
        )
    if run("-c", PROBE).returncode:
        sys.exit(
            "Package import still failed. Check the Python version and error above."
        )
    print("JobPack dependencies are ready.")


if __name__ == "__main__":
    main()
