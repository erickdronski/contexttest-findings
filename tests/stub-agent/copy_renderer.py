"""Offline stand-in for `contexttest report <file>`: copies the JSON to report.html.

Used by the export tool's tests in place of the real renderer. It prints a
line naming the staging directory, as the real renderer does, so tests can
check that the export tool does not repeat it.
"""

import sys
from pathlib import Path

if __name__ == "__main__":
    source = Path(sys.argv[-1])
    target = source.with_name("report.html")
    target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"Wrote {target} (experiment report)")
