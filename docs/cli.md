# CLI reference

```
covtest [-v | -q] <command> [PATH] [options]
```

Every command takes an optional `PATH` (the project directory, default: the current directory).

| Command | Purpose |
|---------|---------|
| [`process`](#covtest-process) | Read `.coverage` and write a snapshot for the current commit |
| [`predict`](#covtest-predict) | Write the list of tests affected by your changes |
| [`merge`](#covtest-merge) | Forward a base snapshot to a new commit using the partial data of a predicted run |
| [`upload`](#covtest-upload) | Upload the current snapshot to a remote server |
| [`diff`](#covtest-diff) | Show which snapshot covtest would use and what changed since |
| [`config list`](#covtest-config-list) | Show the effective configuration and where each value comes from |
| [`debug source`](#covtest-debug-source) | Show a source file with the tests covering each line |
| [`debug summary`](#covtest-debug-summary) | Show file counts for a snapshot |

## Verbosity

`-v` and `-q` work on every command, before or after the subcommand.

| Flag | Level |
|------|-------|
| `-q` | warnings and errors only |
| `-qq` | errors only |
| *(none)* | status lines (default) |
| `-v` | adds timing and detail lines |
| `-vv` | adds debug output |
| `-vvv` | adds raw data dumps |

---

## covtest process

Read the `.coverage` database in the project directory and write `.covtest/<commit>.covtest`.

```
covtest process [PATH]
```

**Notes:**

- `.coverage` must have been produced with `--cov-context=test`.
- On Python 3.14+, produce it with `COVERAGE_CORE=ctrace` (or `[run] core = ctrace`), or through the `covtest.process` plugin. coverage.py's default `sysmon` core loses test contexts for lines shared by several tests. `.coverage` does not record which core was used, so the plugin leaves a flag file, `.covtest/plugin_run`; without it, `covtest process` warns when `COVERAGE_CORE` and `[run] core` don't select `ctrace` or `pytrace`.
- The snapshot is named after the current `HEAD` commit, so the working tree must be **clean**. If it has uncommitted changes, covtest still analyses the data but prints `Covtest not storing data because repo is dirty` and does not save. Add `.coverage` and `.covtest/` to `.gitignore`, otherwise they make the tree dirty.
- Only files inside the project directory are recorded. Virtual environments and installed packages are skipped.
- Returns `-1` if `.coverage` is missing or unreadable.

```bash
covtest process
```

---

## covtest predict

Diff the working tree against the nearest snapshot and write the affected test IDs to `.covtest/covtests.tests`.

```
covtest predict [PATH]
```

The snapshot is the first commit, starting from `HEAD` and going back at most [`max_commits`](configuration.md#max_commits), that has a snapshot, either in `.covtest/` or on the configured [remote server](remote-caching.md).

**Exit codes:**

| Code | Meaning |
|------|---------|
| `0` | Prediction succeeded, the tests file was written |
| `1` | A [configuration file](configuration.md#config-file-guard) changed: run all tests, no file is written |
| `-1` | No snapshot was found |

**Output files** (in `.covtest/`):

| Scenario | File written |
|----------|-------------|
| Normal | `covtests.tests` |
| [Split contexts](configuration.md#split-contexts) | `covtests.<context>.tests`, one per context |

Run the predicted tests by handing the file to pytest:

=== "Linux / macOS"

    ```bash
    pytest $(cat .covtest/covtests.tests)
    ```

=== "Windows"

    ```bat
    pytest @.covtest\covtests.tests
    ```

!!! note
    If the prediction is empty (`Predicted 0 tests`), no file is written and a file left over from a previous run is **not** removed. Check the exit code and the `Predicted N tests` line in scripts, or use the [`-p covtest.predict` plugin](plugins.md), which needs no file.

---

## covtest merge

Create the snapshot for a new commit without re-running the whole suite. See [Incremental snapshots](concepts.md#incremental-snapshots).

```
covtest merge [PATH]
```

Typical flow: run `pytest -p covtest.predict` with local changes (this writes `.covtest/partial.covtest`), commit, then:

```bash
covtest merge
```

covtest remaps the base snapshot's line numbers across the commits in between, saves `.covtest/<new-commit>.covtest` and deletes `partial.covtest`.

**Fails (exit code `1`) when:**

- the working tree is dirty (commit first),
- there is no `partial.covtest` (run `pytest -p covtest.predict` first),
- `HEAD` is the same commit the partial data was based on,
- the base snapshot is missing from `.covtest/`.

---

## covtest upload

Upload `.covtest/<HEAD commit>.covtest` to a remote server with an HTTP `PUT`.

```
covtest upload [PATH] [--url URL] [--user USER --password PASSWORD | --token TOKEN]
```

| Option | Environment variable | `covtest.ini` key | Description |
|--------|---------------------|-------------------|-------------|
| `-U`, `--url URL` | `COVTEST_URL` | `server_url` | Server base URL |
| `-u`, `--user USER` | `COVTEST_USER` | `auth_user` | Username for HTTP basic auth |
| `-p`, `--password PASSWORD` | `COVTEST_PASSWORD` | `auth_password` | Password for HTTP basic auth |
| `-t`, `--token TOKEN` | `COVTEST_TOKEN` | `auth_token` | Bearer token, e.g. a JFrog Artifactory access token |

Command-line options win over environment variables, which win over `covtest.ini`. If a token is given it is used instead of user and password. Prefer environment variables in CI so secrets stay out of process lists and logs.

Returns `1` if no URL is configured, if the snapshot for the current commit does not exist (run `covtest process` first), or if the upload fails.

```bash
# In CI, after covtest process
covtest upload
```

See [Remote caching](remote-caching.md) for the full workflow.

---

## covtest diff

Show which snapshot covtest would use for the current state and a `git diff --stat` since that snapshot.

```
covtest diff [PATH]
```

```
covtest: Covtest data found locally for commit a82a8ec1... (0 commit(s) back)
covtest: git diff: HEAD vs a82a8ec1
  mymath.py | 2 +-
   1 file changed, 1 insertion(+), 1 deletion(-)
```

Returns `-1` if no snapshot is found.

---

## covtest config list

Show every effective configuration value, which `covtest.ini` was found (or where covtest looked), and which environment variables are set. Passwords and tokens are masked as `***`.

```
covtest config list [PATH]
```

```
Config file: (none found)
  Searched:
    <project>/covtest.ini
    <project>/test/covtest.ini
    <project>/tests/covtest.ini
  (and parent directories up to filesystem root)

Environment variables:
  COVTEST_URL          = (not set)
  ...

Effective configuration:
  max_commits          = 20
  server_cache_ttl     = 3600
  server_url           = (not set)
  ...
```

Start here when remote caching doesn't behave as expected.

---

## covtest debug source

Print a source file line by line with the tests that cover each line, using the data in the snapshot.

```
covtest debug source PATTERN [PATH] [--test PATTERN] [--tests-only] [--files-only] [--raw-coverage]
```

| Option | Description |
|--------|-------------|
| `PATTERN` | `fnmatch` pattern matched against file paths in the snapshot, e.g. `'*mymath.py'` |
| `--test PATTERN` | Only show tests whose ID matches this pattern, e.g. `'*test_add*'` |
| `--tests-only` | Only print lines that have at least one test; omit files with none |
| `--files-only` | Only print the paths of files that have covered lines |
| `--raw-coverage` | Read the `.coverage` database instead of the snapshot, showing the line attribution before covtest's mappings are applied |

```
mymath.py  (4 lines with test coverage)
---------------------------------------
  2 | def add(a, b):
    |   -> mymath_test.py::MyMathTest::test_add
  3 |     return a + b
    |   -> mymath_test.py::MyMathTest::test_add
```

Comparing the snapshot view with `--raw-coverage` is the quickest way to see what scope, import and multi-line-statement propagation added, and to find out why a test was or was not selected.

---

## covtest debug summary

Show the number of files in the snapshot and a first-level folder breakdown.

```
covtest debug summary [PATH] [--raw-coverage]
```

```
Files with covtest data: 2

First-level folders:
  mymath_test.py/                           1 files
  mymath.py/                                1 files
```
