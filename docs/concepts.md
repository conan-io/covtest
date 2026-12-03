# How covtest works

covtest has two phases — **process** and **predict** — that together give you line-level test selection from real execution data, with no configuration.

---

## The core idea

Every line of production code is covered by some set of tests. If you know exactly which tests cover which lines, and you know exactly which lines changed, the set of tests you need to run is simply the intersection.

covtest makes that mapping precise and fast.

---

## Phase 1 — Process

After a full test run with coverage contexts enabled, covtest reads the `.coverage` database and builds a compact snapshot:

```bash
pytest --cov=mypackage --cov-context=test   # run with context tracking
covtest process                             # build the snapshot
```

With the [plugin](plugins.md#covtestprocess), `pytest -p covtest.process` does both steps in one command.

Internally, `process` does four things:

### 1. Extract coverage data

`pytest-cov` with `--cov-context=test` stores which test covered which line in the `.coverage` SQLite database. covtest reads this and builds a map, keeping only files inside the project (virtual environments and installed packages are ignored):

```
{ "mypackage/math.py": { 12: {"test_add", "test_sum"}, 18: {"test_sub"}, ... } }
```

### 2. Parse source files

covtest walks the project source with Python's `ast` module to understand code structure — which lines belong to which function or class scope, which statements span several lines, which names are imported and where they are used. This lets it handle cases where a line itself has no direct coverage but is logically part of a covered scope.

### 3. Build extended mappings

Using the AST data, covtest extends the raw coverage map:

- **Scope propagation** — a class or function definition line inherits the tests that ran code inside it, and lines inside a scope can inherit from it as well.
- **Multi-line statements** — every line of a statement that spans several lines is attributed to the tests that executed it, so editing a continuation line selects the right tests.
- **Import propagation** — if `from mypackage.utils import helper` is used by tests A and B, the definition of `helper` in `utils.py` is tagged with those tests.
- **File-open tracking** — if a test opens a data file (e.g. `cities.txt`), that file is recorded as a dependency via the optional `patch_open` fixture.

### 4. Save the snapshot

The result is a gzip-compressed [MessagePack](https://msgpack.org) file stored in `.covtest/<commit-hash>.covtest`. The commit hash is used so that predictions are always made relative to the exact revision the data was collected from, which is why `process` needs a **clean working tree** and why `.covtest/` and `.coverage` belong in your `.gitignore`.

---

## Phase 2 — Predict

```bash
covtest predict         # or: pytest -p covtest.predict
```

### 1. Load the snapshot

Find the nearest ancestor commit that has a snapshot and load it. With the default `max_commits = 20`, covtest tolerates up to 20 commits of drift before giving up.

### 2. Compute the git diff

Run `git diff <snapshot-commit>` against the current working tree to get the exact set of modified and inserted lines per file.

### 3. Select tests

For each modified or deleted line, look up which tests cover it. For inserted lines (new code with no direct coverage entry), covtest finds the innermost enclosing scope in the snapshot and uses the tests that ran code in it after the insertion point — so adding a line inside an existing function predicts the tests that call that function.

The result is a list of test node IDs written to `.covtest/covtests.tests` (or, with the plugin, applied directly as a filter on the collected tests).

If a snapshot is not available locally, covtest can fetch it from a [remote server](remote-caching.md).

---

## Incremental snapshots

A snapshot normally comes from a full run of the suite. `covtest merge` lets you carry a snapshot forward instead, without re-running everything:

1. Make changes and run `pytest -p covtest.predict`. Besides selecting tests, the plugin saves `.covtest/partial.covtest` when the tree is dirty.
2. Commit.
3. Run `covtest merge`. covtest takes the base snapshot, remaps its line numbers across the diff up to `HEAD`, and saves it as the snapshot of the new commit.

Line numbers of modified, inserted and deleted lines are adjusted; entries for deleted files are dropped. See [`covtest merge`](cli.md#covtest-merge).

### Do you need it?

Probably not at first. A common and recommended setup is:

- **Pull requests:** use covtest to run only the affected tests, which is where most of the time is saved.
- **After merge to the main branch:** run the **full** build, with coverage contexts, and publish the new snapshot. Because the full coverage is computed again on every merge, there is nothing to carry forward.

Incremental snapshots only matter if you also apply the optimization to the main-branch builds after a merge. In that case those builds run only part of the suite, so they can't produce a complete snapshot by themselves, and `covtest merge` keeps the snapshot up to date from the base snapshot and the partial run.

### Still run the full build regularly

Even when you merge incrementally, run the full suite regularly, for example nightly or on a schedule, and publish a fresh snapshot from it. A merge remaps the coverage that was already recorded; it does not observe how the new code executes, so the snapshot gradually drifts from reality. No coverage-based selection can see everything either (see [Limitations](#limitations)). A regular full build resets the snapshot to real data and catches anything the selection missed.

---

## What makes it safe

- **Data-driven, not heuristic.** Selection is based on real execution traces, not file names, import graphs, or folder conventions.
- **Line-level granularity.** Changing one line in a 500-line file selects only the tests that executed that specific line.
- **Conservative where it can't be sure.** Unknown situations — a changed config file, no snapshot, a snapshot too old — run the full suite instead of guessing.
- **Config-file guard.** Changes to `pyproject.toml`, `conftest.py`, `.coveragerc`, or other configuration files trigger a full run automatically, because their impact cannot be predicted from line coverage alone.

---

## Limitations

- A test is selected only if it executed a changed line in the reference run. Behaviour that coverage cannot see can be missed: code run through `eval`, `importlib` or metaprogramming, files read by anything other than the builtin `open()` (for example `pathlib` or C extensions), and external state such as databases or environment variables. Run your full suite regularly, for example in CI on merge.
- Snapshots are tied to a commit. If none is found within `max_commits` of `HEAD`, all tests run.
- New test functions added since the snapshot are always included in the prediction.
- Only Python source files are tracked. Other files are tracked only if a test opens them through `open()` while the [`covtest.process` plugin](plugins.md#covtestprocess) is active.
- [Split contexts](configuration.md#split-contexts) need the command-line workflow; the plugins don't handle them.
