import builtins
import os
import sys

import pytest

from covtest.covtest import process, read_configured_core, flag_plugin_run, _SAFE_CORES
from covtest.util.git import git_dirty
from covtest.output import out_info, set_level, INFO, VERBOSE, DEBUG, TRACE


def _covtest_level(config):
    if config.getoption("--covtest-vvv", default=False):
        return TRACE
    if config.getoption("--covtest-vv", default=False):
        return DEBUG
    if config.getoption("--covtest-verbose", default=False):
        return VERBOSE
    return INFO


def _select_coverage_core(folder):
    """On Python 3.14+ coverage.py defaults to the "sysmon" core, which only records a line
    for the first test that runs it, so --cov-context=test loses contexts (covtest issue #1,
    coveragepy#2200). Pick a core that records them. A "ctrace"/"pytrace" chosen by the user,
    through COVERAGE_CORE or "[run] core", is kept. "sysmon" is always replaced, as it gives
    wrong data, and so is an unset core on 3.14+, where it is the default. COVERAGE_CORE beats
    the config file, so it is what we set.
    It must happen before pytest-cov creates its Coverage object.
    A flag file in .covtest tells "covtest process" that this happened, as .coverage doesn't
    store the core.
    """
    core = os.environ.get("COVERAGE_CORE") or read_configured_core(folder)
    if core not in _SAFE_CORES and (core == "sysmon" or sys.version_info >= (3, 14)):
        try:
            from coverage.tracer import CTracer  # noqa: F401
            core = "ctrace"
        except ImportError:  # e.g. no C extension for this build
            core = "pytrace"
        os.environ["COVERAGE_CORE"] = core
    flag_plugin_run(folder)


@pytest.hookimpl(wrapper=True)
def pytest_load_initial_conftests(early_config, parser, args):
    """Auto-set --cov=. and --cov-context=test defaults when not supplied.

    pytest-cov reads known_args_namespace.cov_source inside its own
    pytest_load_initial_conftests(tryfirst=True).  A wrapper impl fires around
    all non-wrappers regardless of registration order, so we can mutate the
    namespace before pytest-cov's hook runs (on yield).
    """
    _select_coverage_core(str(early_config.invocation_params.dir))
    try:
        ns = early_config.known_args_namespace
        if not ns.cov_source:
            ns.cov_source = ["."]
        if not ns.cov_context:
            ns.cov_context = "test"
    except AttributeError:
        pass  # pytest-cov is not installed — nothing to do
    return (yield)


def pytest_addoption(parser):
    try:
        parser.addoption(
            "--covtest-verbose",
            action="store_true",
            default=False,
            help="Show covtest timing/detail output (VERBOSE)",
        )
    except ValueError:
        pass
    try:
        parser.addoption(
            "--covtest-vv",
            action="store_true",
            default=False,
            help="Show covtest debug output (DEBUG)",
        )
    except ValueError:
        pass
    try:
        parser.addoption(
            "--covtest-vvv",
            action="store_true",
            default=False,
            help="Show covtest trace output (TRACE)",
        )
    except ValueError:
        pass


@pytest.fixture(autouse=True)
def patch_open(request):
    context = request.config.getoption("covtest_context", default=None)
    filename = ".covtest/{}file_open".format(context or "")
    original_open = builtins.open
    f = os.path.join(os.getcwd(), filename)
    os.makedirs(os.path.dirname(f), exist_ok=True)

    def myopen(*args, **kwargs):
        original_open(f, "a").write(f"{request.node.nodeid}={args[0]}\n")
        return original_open(*args, **kwargs)

    try:
        builtins.open = myopen
        yield
    finally:
        builtins.open = original_open


def pytest_sessionfinish(session, exitstatus):
    set_level(_covtest_level(session.config))
    case_folder = str(session.startpath)
    if git_dirty(case_folder):
        out_info("working tree has uncommitted changes — snapshot not saved")
        return
    out_info("processing coverage data")
    process(case_folder)
    out_info("done")
