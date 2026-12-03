# Plugins

covtest ships two independent pytest plugins. Use either or both depending on your workflow.

---

## covtest.predict

Filters collected tests to only those predicted to be affected by your current changes.

```bash
pytest -p covtest.predict
```

**What it does:**

1. At the end of collection, finds the nearest snapshot (locally, then on the [remote server](remote-caching.md) if configured) and predicts the affected tests.
2. Deselects every collected test that is not in the predicted set.
3. If no snapshot is found, logs a message and runs all tests: no error, no interruption.
4. If a configuration file changed (see [Configuration](configuration.md#config-file-guard)), runs all tests.
5. If nothing is selected, pytest reports `no tests collected` and exits with code 5.
6. If the working tree has uncommitted changes, saves `.covtest/partial.covtest` at the end of the session, recording the base snapshot and the tests that ran. [`covtest merge`](cli.md#covtest-merge) uses it to build the snapshot for your next commit.

**Typical output:**

```
covtest: predicting tests
covtest: Covtest data found locally for commit a82a8ec1... (0 commit(s) back)
covtest: selected 1 test(s)
collected 2 items / 1 deselected / 1 selected
```

With `--covtest-verbose` you also get the timing of each step: loading the snapshot, computing the diff and selecting tests.

---

## covtest.process

Records which files each test opens and, when the session ends, builds a snapshot from `.coverage`.

```bash
pytest -p covtest.process
```

**What it does:**

1. Defaults `--cov=.` and `--cov-context=test` when you don't pass them, so `pytest -p covtest.process` is enough. Pass your own `--cov=mypackage` to restrict what is measured.
2. Installs an autouse `patch_open` fixture that records which test opened which file in `.covtest/file_open`. This lets covtest track data-file dependencies, such as a test that reads `cities.txt`.
3. After the session, runs the same operation as [`covtest process`](cli.md#covtest-process).
4. Needs a **clean git commit**. With uncommitted changes it prints `working tree has uncommitted changes — snapshot not saved` and skips saving. The test session itself is unaffected.

Requires [pytest-cov](https://pytest-cov.readthedocs.io/) to be installed.

**Typical output (appended to the pytest output):**

```
covtest: processing coverage data
covtest: extract coverage :   2.3s  (148 files)
covtest: parse sources    :  18.4s  (312 files)
covtest: build mappings   :   8.1s
covtest: save snapshot    :   3.2s  (.covtest/<commit>.covtest)
covtest: done
```

---

## Combined mode

Both plugins can be loaded in one command:

```bash
pytest -p covtest.predict -p covtest.process
```

Order does not matter: `covtest.predict` runs at collection time and `covtest.process` runs after the session.

This is meant for the **first run**. With no snapshot yet, `covtest.predict` selects nothing to filter, all tests run, and `covtest.process` creates the snapshot.

!!! warning
    Once a snapshot exists, `covtest.predict` deselects tests, and `covtest.process` would then build a new snapshot from that partial run. Refresh snapshots from a **full** run (`pytest -p covtest.process`, without `covtest.predict`), or use [`covtest merge`](cli.md#covtest-merge) to carry a snapshot forward after a predicted run.

---

## Permanent setup via conftest.py

Instead of passing `-p` flags every time, wire the plugins into `conftest.py`.

**Predict only (recommended for daily development):**

```python
# conftest.py
from covtest.predict import covtest_modifyitems

def pytest_collection_modifyitems(session, config, items):
    return covtest_modifyitems(session, config, items)
```

**Full mode (predict + process, for CI or snapshot refresh runs):**

```python
# conftest.py
pytest_plugins = ["covtest.predict", "covtest.process"]
```

!!! warning
    `conftest.py` is itself one of the [config files](configuration.md#config-file-guard) that force a full run when modified. Set it up once and commit it; don't edit it between predictions.

---

## Split contexts

The plugins do not support [split contexts](configuration.md#split-contexts). Use `covtest process` and `covtest predict` on the command line for those.

---

## Options reference

| Option | Plugin | Description |
|--------|--------|-------------|
| `--covtest-verbose` | both | Timing and detail output |
| `--covtest-vv` | both | Debug output |
| `--covtest-vvv` | both | Raw data dumps |
