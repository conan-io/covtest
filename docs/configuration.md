# Configuration

covtest works with no configuration. Options are read from a `covtest.ini` file and from environment variables.

## covtest.ini

```ini
[covtest]
# How many commits back to search for a snapshot (default: 20)
max_commits = 20

# Seconds to remember "not found on the server" answers (default: 3600)
server_cache_ttl = 3600

# Remote server for downloading and uploading snapshots (optional)
server_url = https://covtest.example.com/myproject

# Authentication for the server (optional, prefer environment variables)
# auth_user = ci-bot
# auth_password = ...
# auth_token = ...
```

**Where covtest looks**, in order, using the first file found:

1. `<project>/covtest.ini`
2. `<project>/test/covtest.ini`
3. `<project>/tests/covtest.ini`
4. `covtest.ini` in each parent directory, up to the filesystem root

Run `covtest config list` to see which file was used and the resulting values.

!!! note
    covtest does not read `pyproject.toml`, `pytest.ini` or `setup.cfg`. Use `covtest.ini` and the environment variables below.

## Environment variables

Environment variables override `covtest.ini`.

| Variable | Overrides | Description |
|----------|-----------|-------------|
| `COVTEST_URL` | `server_url` | Server base URL |
| `COVTEST_USER` | `auth_user` | Username for HTTP basic auth |
| `COVTEST_PASSWORD` | `auth_password` | Password for HTTP basic auth |
| `COVTEST_TOKEN` | `auth_token` | Bearer token (e.g. a JFrog Artifactory access token) |

---

## Options

### max_commits

**Default:** `20`

How many commits back, counting from `HEAD`, covtest searches for a snapshot. If you make 5 commits before refreshing the snapshot, covtest finds the one 5 commits back and predicts relative to it. If none is found within the limit, all tests run.

```ini
max_commits = 50
```

Increase it for long-running branches where the snapshot may be many commits behind. A larger value also means more server lookups when [remote caching](remote-caching.md) is enabled.

---

### server_cache_ttl

**Default:** `3600` (one hour)

When a commit is looked up on the server and not found, covtest remembers that for this many seconds (in `.covtest/server_not_found.json`), so repeated runs don't query the server for the same commits again.

```ini
server_cache_ttl = 7200
```

---

### server_url

**Default:** not set

Base URL of the snapshot server. When set, `covtest predict` and `-p covtest.predict` download the snapshot for the nearest ancestor commit that has one if it isn't available locally, and `covtest upload` pushes to this URL.

```ini
server_url = https://covtest.example.com/myproject
```

See [Remote caching](remote-caching.md).

---

### auth_user, auth_password, auth_token

**Default:** not set

Credentials sent to the server on both download and upload. Use either a token (sent as `Authorization: Bearer ...`) or user and password (HTTP basic auth). If a token is set it takes precedence.

Avoid committing secrets in `covtest.ini`; set `COVTEST_USER`/`COVTEST_PASSWORD` or `COVTEST_TOKEN` in your CI secrets instead.

---

## Split contexts

When the same test suite runs under several configurations, for example on different operating systems, you can keep the results apart so that each configuration is predicted separately.

**1. Tag each coverage run** with a static context in `.coveragerc`:

```ini
# .coveragerc on the Windows runner
[run]
context = windows
```

```bash
pytest -m windows --cov=. --cov-context=test
```

covtest sees the tests as `windows|mymath_test.py::MyMathTest::test_add`.

**2. Combine the runs** into one `.coverage` file (for example with `coverage combine` after collecting the `.coverage.*` files from each runner), then build a single snapshot:

```bash
covtest process
```

**3. Predict.** covtest writes one file per context:

```bash
covtest predict
# .covtest/covtests.windows.tests
# .covtest/covtests.linux.tests
```

**4. Run each context's tests** on the matching runner:

```bash
pytest @.covtest/covtests.windows.tests -m windows
pytest @.covtest/covtests.linux.tests   -m linux
```

!!! warning
    The `-p covtest.predict` plugin compares plain test IDs, so it does not understand context-prefixed IDs. Use `covtest predict` and the generated files when you use split contexts.

---

## Config-file guard

When any of these files changes, covtest cannot tell which tests are affected and runs everything:

```
requirements*.txt    pyproject.toml    setup.py    setup.cfg
pytest.ini           tox.ini           .coveragerc  conftest.py
```

The match is on the file name, in any directory. `covtest predict` exits with code `1` and writes no file; the `-p covtest.predict` plugin leaves the collected tests untouched.
