# covtest

**Coverage-guided test selection for pytest.** Run only the tests affected by your changes.

covtest maps which tests exercise which lines of code, then uses git diffs to predict the minimal set of tests that need to run. In large projects this can reduce CI time from minutes to seconds.

> **Status:** alpha. Feedback is welcome.

- **User documentation:** <https://covtest.conan.io>
- **Support:** open a ticket in [GitHub issues](https://github.com/conan-io/covtest/issues) in this repository.

---

## How it works

1. **Process** — after a full test run, covtest reads the `.coverage` database and stores a compact test-to-line mapping in a `.covtest` file.
2. **Predict** — when you make changes, covtest diffs the current working tree against the last processed commit and returns only the tests that cover the modified lines.

The prediction is line-level and based on real execution data: a test is selected when it executed a changed line. When covtest can't be sure (a changed config file, no snapshot), it runs everything.

---

## Installation

```bash
pip install covtest
```

Requires Python 3.9+ and a project that uses [pytest-cov](https://pytest-cov.readthedocs.io/) with **context tracking enabled**.

---

## Quick start

### Step 1 — run your full test suite with coverage contexts

```bash
pytest --cov=mypackage --cov-context=test
```

The `--cov-context=test` flag is what lets covtest know which test covered which line.

> **Python 3.14+:** coverage.py defaults to its `sysmon` core, which records a line shared by several tests for only the first one, so `covtest predict` can skip tests. Run the suite with `COVERAGE_CORE=ctrace` (or `[run] core = ctrace` in your coverage config). The `covtest.process` pytest plugin does this for you.

### Step 2 — process the coverage data

```bash
covtest process
```

This reads `.coverage` and writes `.covtest/<commit>.covtest`. It needs a clean git working tree, so add `.coverage` and `.covtest/` to your `.gitignore`.

### Step 3 — make some changes, then predict

```bash
# edit src/mypackage/math.py ...
covtest predict
```

covtest writes the affected test IDs to `.covtest/covtests.tests` (one per line).

### Step 4 — run only the affected tests

```bash
pytest $(cat .covtest/covtests.tests)   # Linux / macOS
pytest @.covtest/covtests.tests         # Windows
```

---

## Plugin mode

covtest ships two independent pytest plugins that can be used together or separately.

### Predict only (fast — normal dev loop)

```bash
pytest -p covtest.predict
```

Filters the collected tests down to only those affected by your current changes. On the first run (no `.covtest` data yet) all tests execute normally.

You can also wire it permanently via `conftest.py`:

```python
from covtest.predict import covtest_modifyitems

def pytest_collection_modifyitems(session, config, items):
    return covtest_modifyitems(session, config, items)
```

### Process (collect coverage and build the snapshot)

```bash
pytest -p covtest.process
```

Sets `--cov=.` and `--cov-context=test` for you (pass your own `--cov=mypackage` to override), tracks which files each test opens (`patch_open` fixture) and, after the session, reads `.coverage` and writes the `.covtest` snapshot. Requires a clean git commit — it skips saving, with a message, if the working tree is dirty.

### Combined

```bash
pytest -p covtest.predict -p covtest.process
```

Meant for the **first** run: with no snapshot all tests run and the snapshot is created. Once a snapshot exists, `covtest.predict` deselects tests, so refresh snapshots from a full `pytest -p covtest.process` run, or carry one forward with `covtest merge` (below).

---

## Split contexts (multi-OS / multi-configuration)

When the same test suite runs on several platforms, tag each coverage run with a static context in `.coveragerc` (`[run]` → `context = windows`), combine the `.coverage` files, and run `covtest process` once. `covtest predict` then writes one file per context: `covtests.windows.tests`, `covtests.linux.tests`. Split contexts need the CLI; the plugins don't support them. See [docs/configuration.md](docs/configuration.md#split-contexts).

---

## Remote caching

In a CI/CD environment every branch has its own coverage snapshot. covtest can push and pull these snapshots to/from a simple HTTP file server so developers always get predictions even on a fresh checkout.

**Upload** (in CI, after processing):

```bash
covtest upload   # authenticates with COVTEST_TOKEN, or COVTEST_USER + COVTEST_PASSWORD
```

**Download** (automatic) — `covtest predict` and the plugin both pull from the server automatically when `server_url` is configured.

The server protocol is plain HTTP PUT/GET. Any server that supports both will work: a JFrog Artifactory generic repository, nginx with `dav_methods PUT`, an S3 bucket behind a pre-signed URL proxy, etc.

---

## Configuration

Create `covtest.ini` in the project root (or `test/covtest.ini` / `tests/covtest.ini`; parent directories are searched too):

```ini
[covtest]
# How many commits back to search for a snapshot (default: 20)
max_commits = 20

# Seconds to remember "not found on the server" answers (default: 3600)
server_cache_ttl = 3600

# Remote server for downloading/uploading snapshots (optional)
server_url = https://covtest.example.com/myproject
```

Authentication for the server can be set with `COVTEST_TOKEN` (bearer token) or `COVTEST_USER` + `COVTEST_PASSWORD` (basic auth); `COVTEST_URL` overrides `server_url`. Run `covtest config list` to see the effective configuration.

### Configuration files that force a full run

When any of the following files is modified, covtest cannot safely predict which tests are affected, so all tests run:

`requirements*.txt`, `pyproject.toml`, `setup.py`, `setup.cfg`, `pytest.ini`, `tox.ini`, `.coveragerc`, `conftest.py`

---

## CLI reference

```
covtest [-v | -q] <command> [path]
```

| Command | Purpose |
|---------|---------|
| `process` | Read `.coverage` and write `.covtest/<commit>.covtest` (clean tree required) |
| `predict` | Write affected test IDs to `.covtest/covtests.tests` (`covtests.<context>.tests` for split contexts). Exit code `1`: a config file changed, run all tests; `-1`: no snapshot |
| `merge` | Carry the base snapshot forward to the current commit using the `partial.covtest` saved by `pytest -p covtest.predict` |
| `upload` | Upload the snapshot for the current commit (`--url`, `--token`, `--user`, `--password`) |
| `diff` | Show which snapshot is used and a `git diff --stat` since then |
| `config list` | Show the effective configuration and its sources |
| `debug source PATTERN` / `debug summary` | Inspect which tests cover which lines |

See [docs/cli.md](docs/cli.md) for all options.

---

## Running covtest's own tests

```bash
pip install -e ".[dev]"   # required: the tests spawn pytest subprocesses that import covtest

# Everything except the benchmarks
pytest

# Fast: unit + integration
pytest test/unittest test/integration

# End-to-end (slower, requires git)
pytest test/e2e

# Benchmark (clones the Conan repository — very slow)
pytest test/benchmark
```

---

## License

covtest is licensed under the [Apache License 2.0](LICENSE).
