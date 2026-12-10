# FAQ

## How is covtest different from pytest-testmon?

[pytest-testmon](https://testmon.org/) solves the same problem — run only the tests affected by your changes — with the same raw material: coverage data from `coverage.py`. The two tools make different design choices.

| | covtest | pytest-testmon |
|---|---|---|
| **Data** | Standard `pytest-cov` output (`--cov-context=test`), turned into a snapshot | Collects its own data while running with `--testmon` |
| **When data is updated** | Explicitly: a full run on a clean commit, or `covtest merge` after a predicted run | On every run with `--testmon` |
| **What identifies the baseline** | A **git commit**: one snapshot per commit, found by walking back from `HEAD` | The last run: a single `.testmondata` file, independent of version control |
| **How changes are detected** | `git diff` against the snapshot commit, mapped to **lines** | Checksums of code blocks (functions, classes, module bodies) |
| **Sharing between machines** | Built in: snapshots are plain files, uploaded and downloaded over HTTP by commit, with token or basic auth | The data file can be copied or cached by hand; the project offers a hosted service for CI |
| **Other inputs** | Opened data files (opt-in via the `covtest.process` plugin, `open()` only); changes to config files force a full run | Environment variables, Python version and third-party package versions |
| **Multiple configurations** | Split contexts (for example per OS) in one snapshot | `--testmon-env` keeps separate data per environment |
| **Usage** | `pytest -p covtest.predict` or `covtest predict` | `pytest --testmon` |
| **Introspection** | `covtest debug source` shows which tests cover each line | — |
| **License** | Apache 2.0 | MIT |

*The testmon column reflects its public documentation at the time of writing. If something is out of date, please [open an issue](https://github.com/conan-io/covtest/issues).*

### Why covtest?

- **Snapshots tied to commits fit CI and agent workflows.** CI builds the snapshot for a commit once, uploads it, and any developer or agent checkout downloads the nearest one. Nothing depends on the state of a local data file or on who ran the suite last.
- **Predictions are reproducible.** The same commit, snapshot and diff always give the same selection, because the baseline is a commit rather than whatever the last local run recorded.
- **Line-level selection.** Changing one line selects the tests that executed that line. A change to code a test never executed doesn't select it.
- **It builds on tooling you already run.** The input is ordinary `pytest-cov` data, so there is no separate data-collection mechanism to learn or trust.
- **Incremental updates.** `covtest merge` carries a snapshot forward across commits without re-running the full suite.

Both tools share the fundamental limits of coverage-based selection: behaviour that coverage can't see, such as external services or dynamic code, can be missed, so keep running your full suite regularly (for example in CI on merge).

---

## Why does `covtest process` say the repository is dirty?

A snapshot is named after the current commit, so it is only saved from a clean working tree. Untracked files count: add `.coverage` and `.covtest/` to your `.gitignore`. See [Getting started](getting-started.md).

## What happens when there is no snapshot?

All tests run. covtest never blocks a test run because data is missing: with the plugin you just see `no covtest data found — running all tests`. See [How it works](concepts.md#limitations).

## How old can a snapshot be?

covtest looks back up to [`max_commits`](configuration.md#max_commits) commits (default 20) from `HEAD`. Older than that, all tests run. Refresh the snapshot from CI on your main branch, or use [`covtest merge`](cli.md#covtest-merge).

## Which files make covtest run everything?

Changes to `requirements*.txt`, `pyproject.toml`, `setup.py`, `setup.cfg`, `pytest.ini`, `tox.ini`, `.coveragerc` or `conftest.py`. See [Config-file guard](configuration.md#config-file-guard).

## Why does `covtest process` warn about the `sysmon` core?

On Python 3.14, coverage.py measures with `sysmon` by default. With `--cov-context=test` that core records a line shared by several tests for only the first one, so `covtest predict` can deselect tests that should run. Use the `covtest.process` plugin (it selects `ctrace` for you), or set `COVERAGE_CORE=ctrace` / `[run] core = ctrace`. If you already did, the warning is safe to ignore. See [issue 1](https://github.com/conan-io/covtest/issues/1).

## Can I use covtest without pytest-cov?

No. covtest reads the database that `pytest-cov` writes with `--cov-context=test`. The `covtest.process` plugin sets `--cov=.` and that context for you when `pytest-cov` is installed.
