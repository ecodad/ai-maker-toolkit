"""Copy the shared files from lib/ into every skill that needs them.

    python tools/sync_lib.py          copy
    python tools/sync_lib.py --check  report differences, change nothing (exit 1 if any)

Each skill must work on its own when it is zipped and uploaded to a chat app, so each
carries its own copy. Edit the files in lib/ only, then run this.
"""
import filecmp
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COPIES = {
    "lbrn2.py": ["laser-test-grid/scripts", "laser-file-check/scripts", "laser-fit-tests/scripts"],
    "FORMAT.md": ["laser-test-grid/references", "laser-file-check/references",
                  "laser-fit-tests/references"],
}


def main(argv):
    check = "--check" in argv
    stale = 0
    for name, targets in COPIES.items():
        src = ROOT / "lib" / name
        for t in targets:
            dst = ROOT / "skills" / t / name
            same = dst.exists() and filecmp.cmp(src, dst, shallow=False)
            if same:
                continue
            stale += 1
            if check:
                print(f"out of date: {dst.relative_to(ROOT)}")
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
                print(f"copied {name} -> {dst.relative_to(ROOT)}")
    if check and stale:
        return 1
    print("all copies match lib/" if not stale or not check else "")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
