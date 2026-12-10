# Getting started

## Requirements

- Python 3.9 or later
- [pytest](https://pytest.org) 7.0+
- [pytest-cov](https://pytest-cov.readthedocs.io/) 4.0+
- A git repository (covtest uses git to diff against the snapshot commit)

## Install

```bash
pip install covtest
```

For development use, add it to your project's dev dependencies:

```toml
# pyproject.toml
[project.optional-dependencies]
dev = ["covtest"]
```

Add covtest's working files to `.gitignore`. They must not make the working tree look dirty, because snapshots are only saved from a clean commit:

```
.coverage
.covtest/
```

---

## Step 1 — Run your full test suite with coverage contexts

covtest needs `--cov-context=test` to know which test covered which line:

```bash
pytest --cov=mypackage --cov-context=test
```

Replace `mypackage` with the name of the package you want to track. You can also use `--cov=.` to cover everything.

!!! warning "Python 3.14+"
    coverage.py uses its `sysmon` core by default on Python 3.14, which records a line shared by several tests for only the first one, so `covtest predict` can skip tests. Run the command above with `COVERAGE_CORE=ctrace` (or set `core = ctrace` under `[run]` in your coverage config). The [`covtest.process` plugin](plugins.md) selects it for you. `covtest process` prints a warning if it cannot tell that a safe core was used.

---

## Step 2 — Build the snapshot

```bash
covtest process
```

This reads `.coverage` and writes `.covtest/<commit-hash>.covtest` — a compact, gzip-compressed mapping of tests to lines. The commit hash ties the snapshot to the exact revision it was built from.

!!! note
    `covtest process` must be run on a **clean git commit**. If the working tree has uncommitted changes, covtest prints a warning and skips saving, because it cannot tie the data to a stable reference point.

Typical output (the timings are illustrative, from a large project):

```
covtest: processing coverage data
covtest: extract coverage :   2.3s  (148 files)
covtest: parse sources    :  18.4s  (312 files)
covtest: build mappings   :   8.1s
covtest: save snapshot    :   3.2s  (.covtest/a82a8ec1....covtest)
covtest: total            :  32.0s
covtest: done
```

---

## Step 3 — Make some changes

Edit a source file. covtest will detect exactly which lines changed.

---

## Step 4 — Predict

```bash
covtest predict
```

covtest diffs the working tree against the snapshot commit and writes the affected test IDs to `.covtest/covtests.tests`:

```
covtest: predicting tests
covtest: Covtest data found locally for commit a82a8ec1... (0 commit(s) back)
covtest: Predicted 1 tests
covtest: Saving file with predicted tests covtests.tests
covtest: done
```

```
$ cat .covtest/covtests.tests
mymath_test.py::MyMathTest::test_add
```

Use `covtest diff` to see which snapshot was picked and what changed since, and `covtest debug source 'mymath.py'` to see which tests cover each line of a file.

---

## Step 5 — Run only the predicted tests

=== "Linux / macOS"

    ```bash
    pytest $(cat .covtest/covtests.tests)
    ```

=== "Windows"

    ```bat
    pytest @.covtest\covtests.tests
    ```

---

## Plugin mode — all in one

Instead of running `covtest process` and `covtest predict` separately, use the pytest plugins.

**Predict only** (your normal dev loop — fast):

```bash
pytest -p covtest.predict
```

This filters the collected tests down to only those affected by your changes. If no snapshot exists yet, all tests run normally.

**Process** (after a clean commit, with the full suite — builds the snapshot):

```bash
pytest -p covtest.process
```

This sets `--cov=.` and `--cov-context=test` for you (pass your own `--cov=mypackage` to override the target) and builds the snapshot when the run ends.

See [Plugins](plugins.md) for permanent `conftest.py` setup.

---

## Keeping the snapshot current

Snapshots belong to a commit, and covtest searches up to [`max_commits`](configuration.md#max_commits) commits back, so it keeps working while the snapshot ages.

The recommended setup:

- **Pull requests:** run only the affected tests with `pytest -p covtest.predict`.
- **After merge to your main branch:** run the **full** suite on the clean commit with `pytest -p covtest.process` (typically in CI) and [upload](remote-caching.md) the new snapshot. This recomputes the full coverage every time, so you don't need anything else.
- **Regularly:** keep running the full build even if you later optimize more of your pipeline. It is what keeps the snapshot grounded in real execution data.

If you also apply the optimization to the main-branch builds after a merge, those builds can't produce a complete snapshot. Use [`covtest merge`](cli.md#covtest-merge) there to carry the snapshot forward, and still run a full build regularly. See [Incremental snapshots](concepts.md#incremental-snapshots).

---

## Sharing snapshots

Don't commit `.covtest/`: a snapshot is named after a commit hash, so it can't be part of that commit, and committing it would make later runs see a dirty tree. To give teammates and CI agents a snapshot on a fresh checkout, use [remote caching](remote-caching.md): CI builds the snapshot and runs `covtest upload`, and `covtest predict` downloads the nearest one automatically.

---

## Next steps

- [How it works](concepts.md) — understand the prediction algorithm
- [Plugins](plugins.md) — wire covtest permanently into your workflow
- [CLI reference](cli.md) — every command, including `merge`, `diff` and `debug`
- [Configuration](configuration.md) — `covtest.ini`, environment variables, split contexts
