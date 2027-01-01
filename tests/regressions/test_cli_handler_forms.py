"""CLI handler forms: a broken pipe from a runner is not an
internal failure. It propagates to the main wrapper, which
silences stdout and returns the standing code with no error
line and no traceback.
"""

import brainstew.cli as cli


def test_runner_broken_pipe_is_not_internal_failure(tmp_path, monkeypatch, capsys):
    def broken_runner(request):
        raise BrokenPipeError("closed pipe")

    monkeypatch.setattr(cli, "_run_log", broken_runner)
    code = cli.main(["log", "--root", str(tmp_path)])
    captured = capsys.readouterr()
    assert code == cli.ExitCode.Failure.value
    assert "internal failure" not in captured.err
    assert "Traceback" not in captured.err
