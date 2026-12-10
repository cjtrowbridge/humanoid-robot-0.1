"""Run the selected host bootstrap.
Forward command-line options and preserve its exit status.
"""

from pathlib import Path
import runpy


if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).with_name("bootstrap-v1.py")), run_name="__main__")
