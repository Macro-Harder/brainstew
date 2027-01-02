"""Handler result forms: a handler that returns a named fault
value states that value in the function docstring, and a handler
that raises on every path states both branches, so the handler
form stands readable from the code alone.
"""

import ast
import pathlib
import re

import brainstew.cli as cli
import brainstew.log as log_module


def handler_if(module_file, function_name, exception_name):
    tree = ast.parse(pathlib.Path(module_file).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == function_name:
            for child in ast.walk(node):
                if isinstance(child, ast.ExceptHandler) and child.type is not None:
                    if ast.unparse(child.type) == exception_name:
                        for stmt in child.body:
                            if isinstance(stmt, ast.If):
                                return stmt
    raise AssertionError("handler not found: " + function_name)


def test_tying_fault_result_named_in_runner_docstrings():
    assert "_tying_fault" in (cli._run_log.__doc__ or "")
    assert "_tying_fault" in (cli._run_lint.__doc__ or "")
    assert "_tying_fault" in (cli._run_search.__doc__ or "")


def test_standing_code_named_in_lint_runner_docstring():
    assert re.search(r"\bcode\b", cli._run_lint.__doc__ or "")


def test_malformed_result_named_in_log_parser_docstring():
    assert "Malformed" in (log_module._parse_log_lines.__doc__ or "")


def test_lint_tying_handler_states_both_branches():
    branch = handler_if(cli.__file__, "_run_lint", "TyingReadProblem")
    assert branch.orelse


def test_guarded_open_handler_states_both_branches():
    import brainstew.pages as pages

    branch = handler_if(pages.__file__, "_guarded_open", "OSError")
    assert branch.orelse
