"""Module entry point for Brainstew.

Imports main from brainstew.cli, calls it with the process
argument list, and exits with its return code. An interrupt
signal that lands while this module stands, during the import
of brainstew.cli or during the call, is closed over in the
internal failure form of the exit table: one error line where
a line can stand, no traceback, exit code 1. No other logic
stands here.
"""

import sys


def _write_error_line() -> None:
    """Write the one error line where a line can stand.

    A closed or full stderr takes no line, and that failure
    never raises over the exit code.
    """
    stream = sys.stderr
    if stream is None:
        return
    try:
        stream.write("error: .: wiki: internal failure\n")
        stream.flush()
    except (OSError, ValueError, AttributeError):
        return


try:
    from brainstew.cli import main
except KeyboardInterrupt:
    _write_error_line()
    sys.exit(1)

if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        _write_error_line()
        sys.exit(1)
