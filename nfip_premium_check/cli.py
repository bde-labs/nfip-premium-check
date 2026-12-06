import sys
from typing import List

from .checks import NOTE, evaluate
from .model import MAX_BYTES, InputError, parse_policies

USAGE = "error: expected POLICIES_CSV"


def read(path: str) -> bytes:
    try:
        with open(path, "rb") as fh:
            data: bytes = fh.read(MAX_BYTES + 1)
    except OSError:
        raise InputError("cannot read file")
    return data


def main(argv: List[str]) -> int:
    if len(argv) != 1 or argv[0] == "" or argv[0].startswith("--"):
        sys.stderr.write(USAGE + chr(10))
        return 2
    path = argv[0]
    try:
        found = evaluate(parse_policies(read(path)))
    except InputError as exc:
        sys.stderr.write("error: %s: %s" % (path, exc) + chr(10))
        return 2
    lines = ["policy %s: %s: %s" % (pid, field, text) for pid, field, _, text in found]
    errors = sum(1 for f in found if f[2] == "error")
    warnings = len(found) - errors
    if found:
        lines.append("problems: %d errors, %d warnings" % (errors, warnings))
    else:
        lines.append("no premium-line problems")
    lines.append(NOTE)
    sys.stdout.write("".join(x + chr(10) for x in lines))
    return 1 if errors > 0 else 0


def main_cli() -> int:
    """Run the console command."""
    import sys
    return main(sys.argv[1:])
