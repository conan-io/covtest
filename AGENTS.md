# AGENTS.md

covtest is a pytest plugin and CLI for coverage-guided test selection. User documentation lives in `docs/` and is published at https://covtest.conan.io. Read `docs/concepts.md` for how the process and predict phases work.

## Layout

- `covtest/covtest.py`: core of `process` (coverage extraction, snapshot creation) and `predict` (diff against the snapshot commit, test selection)
- `covtest/ast_parser.py`, `covtest/ast_mappings.py`: AST parsing and the projections that extend raw coverage (scopes, multi-line statements, globals, imports)
- `covtest/covtest_data.py`: the `.covtest` snapshot format (gzip + msgpack)
- `covtest/incremental.py`: `covtest merge`, which remaps a snapshot onto a newer commit
- `covtest/predict.py`, `covtest/process.py`: the `covtest.predict` and `covtest.process` pytest plugins
- `covtest/cli/`: argument parsing and CLI commands
- `covtest/config.py`, `covtest/remote.py`: `covtest.ini` lookup and snapshot upload/download

## Setup and tests

```bash
pip install -e ".[dev]"
pytest -o log_cli=false                                  # everything except benchmarks
pytest test/unittest test/integration -o log_cli=false   # fast loop
```

- The install must be editable because integration and e2e tests spawn `pytest` subprocesses that import covtest.
- The tests create throwaway git repositories and commit to them, so git needs `user.name` and `user.email` configured.
- `pytest.ini` enables DEBUG live logging. `-o log_cli=false` keeps the output short. Drop it when debugging a failure.
- `pytest test/benchmark` clones large third-party repositories and is very slow. Run it only when asked.

## Integration cases

`test/integration/cases/<group>/src/` is a small project with its own tests. Every other folder in `<group>/` is a change: its files are copied over `src/`, and its `test.json` lists the test IDs that `predict_tests` must return. A new group also needs a test function in `test/integration/test_cases.py`.

## Compatibility

CI runs Python 3.9 to 3.14 on Linux and Windows. Keep code compatible with 3.9. File keys in snapshots and diffs are project-relative paths with forward slashes, so normalize new paths with `.replace("\\", "/")`. On Python 3.14 coverage.py defaults to the `sysmon` core, which records a line shared by several tests for only the first one. covtest needs `ctrace` (see `_select_coverage_core` in `covtest/process.py`).

## Docs

When CLI behavior or options change, update both `docs/` and `README.md`, which repeats the quick start, CLI table and configuration. Check the docs with `pip install -e ".[docs]"` and `mkdocs build --strict`. `docs/llms.txt` is a handwritten index for LLMs, so update it when adding a page or changing something its agent notes cover. `docs/hooks.py` generates `llms-full.txt` from the pages in `nav`.
