"""Run the emulator checks in separate processes without creating bytecode files."""
from pathlib import Path
import subprocess
import sys


if __name__ == "__main__":
    for script in sorted(Path(__file__).parent.glob("check_*.py")):
        subprocess.run([sys.executable, "-B", str(script)], check=True)
