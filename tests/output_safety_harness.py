"""Output safety harness (plan section 11.5), build side only.

This harness is a named artefact of the output safety case. It runs a
command (the sealed command is python3 -m brainstew lint --strict
--root tests/fixtures/output-safety-wiki, run with the product tree
root as working directory), captures the command standard output
(file descriptor 1) in a temporary file, and publishes that capture
to the final output path only when the child exits successfully, by
an atomic replace from the same directory. An interrupted or failed
run therefore never publishes: a final path that was absent stays
absent, and a final path preseeded with known bytes keeps exactly
those bytes, never a prefix of the new report. A following successful
run publishes the complete report.

The half publication claim this harness supports is a property of
this harness arrangement only, never of the product output: run with
no harness, as operators run it, an interrupted product run can leave
a partial report on a terminal or in a pipe.

Kill variants: the caller may name a signal (SIGINT or SIGKILL) that
the harness sends to the child as soon as the child has started, so
the run is interrupted mid write. The harness then does not publish,
removes its capture file, and returns a non-zero code.

Use as a module: run_capture(command, cwd, final_path, kill_signal).
Use as a script:
    python3 tests/output_safety_harness.py --final PATH
        [--kill SIGINT|SIGKILL] -- COMMAND [ARG ...]
The script exits 0 only when the child exited 0 and the capture was
published; otherwise it exits with the child code, or 1 when the
child was killed by a signal.
"""

import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

SIGNALS = {
    "SIGINT": signal.SIGINT,
    "SIGKILL": signal.SIGKILL,
}


def run_capture(command, cwd, final_path, kill_signal=None):
    final_path = Path(final_path)
    final_path.parent.mkdir(parents=True, exist_ok=True)
    fd, capture_name = tempfile.mkstemp(
        prefix=final_path.name + ".", suffix=".capture", dir=str(final_path.parent)
    )
    capture_path = Path(capture_name)
    try:
        with os.fdopen(fd, "wb") as capture:
            child = subprocess.Popen(
                list(command), cwd=str(cwd), stdout=capture,
                stderr=subprocess.PIPE,
            )
            if kill_signal is not None:
                child.send_signal(kill_signal)
            _, stderr = child.communicate()
        if child.returncode == 0:
            os.replace(capture_path, final_path)
        else:
            capture_path.unlink(missing_ok=True)
            if stderr:
                sys.stderr.write(stderr.decode("utf-8", "replace"))
        return child.returncode
    except BaseException:
        capture_path.unlink(missing_ok=True)
        raise


def main(argv):
    args = list(argv[1:])
    if "--" not in args:
        sys.stderr.write("usage: output_safety_harness.py --final PATH [--kill SIGNAL] -- COMMAND [ARG ...]\n")
        return 2
    split = args.index("--")
    options = args[:split]
    command = args[split + 1:]
    final_path = None
    kill_signal = None
    index = 0
    while index < len(options):
        if options[index] == "--final" and index + 1 < len(options):
            final_path = options[index + 1]
            index += 2
        elif options[index] == "--kill" and index + 1 < len(options):
            name = options[index + 1]
            if name not in SIGNALS:
                sys.stderr.write("unknown kill signal: " + name + "\n")
                return 2
            kill_signal = SIGNALS[name]
            index += 2
        else:
            sys.stderr.write("unknown option: " + options[index] + "\n")
            return 2
    if final_path is None or not command:
        sys.stderr.write("usage: output_safety_harness.py --final PATH [--kill SIGNAL] -- COMMAND [ARG ...]\n")
        return 2
    code = run_capture(command, Path.cwd(), final_path, kill_signal)
    if code < 0:
        return 1
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
