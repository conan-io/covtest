# Remote caching

Snapshots are named after commit hashes, so they can be shared. Remote caching lets CI publish the snapshot for each commit and lets developers and agents download the nearest one on a fresh checkout, with no `covtest process` run first.

---

## How it works

1. **CI runs the full suite** on a clean commit, runs `covtest process`, then `covtest upload`.
2. The snapshot is stored with an HTTP `PUT` at `<server_url>/<commit-hash>.covtest`.
3. **Developers** run `covtest predict` or `pytest -p covtest.predict`. For each commit from `HEAD` back to [`max_commits`](configuration.md#max_commits), covtest first looks in `.covtest/`, then asks the server (`GET <server_url>/<commit-hash>.covtest`). The first hit is downloaded and used.
4. **Misses are remembered** for [`server_cache_ttl`](configuration.md#server_cache_ttl) seconds, in `.covtest/server_not_found.json`, so repeated runs don't query the server for the same commits.

Downloads never fail a run: if the server is unreachable or has no snapshot, covtest warns and all tests run.

---

## Configuration

```ini
# covtest.ini
[covtest]
server_url = https://covtest.example.com/myproject
```

Credentials go in the environment (see [Authentication](#authentication)). `covtest config list` shows what covtest actually picked up.

---

## Authentication

covtest sends the same credentials on download and upload.

| Method | Settings | Header |
|--------|----------|--------|
| Bearer token | `COVTEST_TOKEN` / `--token` / `auth_token` | `Authorization: Bearer <token>` |
| Basic auth | `COVTEST_USER` + `COVTEST_PASSWORD` / `--user` + `--password` / `auth_user` + `auth_password` | `Authorization: Basic ...` |

A token takes precedence when both are set.

### JFrog Artifactory

A **generic** repository works out of the box: it accepts `PUT` and `GET` on arbitrary paths, and an access token is sent as a bearer token.

```ini
[covtest]
server_url = https://mycompany.jfrog.io/artifactory/covtest-generic/myproject
```

```bash
export COVTEST_TOKEN=<access token>
covtest upload
```

---

## Server setup

The protocol is plain HTTP: `PUT` to upload and `GET` to download, with the file name `<commit-hash>.covtest` appended to `server_url`. Any server that supports both works.

### nginx with WebDAV

```nginx
location /covtest/ {
    root /var/www;
    dav_methods PUT;
    create_full_put_path on;
    dav_access user:rw group:r all:r;
    autoindex on;
}
```

### Object storage

Put a small proxy in front of the bucket that accepts `PUT` and forwards it to a pre-signed upload URL. Downloads can be served directly from the bucket or a CDN.

### Simple Python server (for local testing)

```python
# serve.py — development only, no auth
from http.server import HTTPServer, BaseHTTPRequestHandler
import os

class Handler(BaseHTTPRequestHandler):
    ROOT = "snapshots"

    def do_PUT(self):
        path = os.path.join(self.ROOT, self.path.lstrip("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        length = int(self.headers["Content-Length"])
        with open(path, "wb") as f:
            f.write(self.rfile.read(length))
        self.send_response(201)
        self.end_headers()

    def do_GET(self):
        path = os.path.join(self.ROOT, self.path.lstrip("/"))
        if os.path.isfile(path):
            self.send_response(200)
            self.end_headers()
            with open(path, "rb") as f:
                self.wfile.write(f.read())
        else:
            self.send_response(404)
            self.end_headers()

HTTPServer(("", 8765), Handler).serve_forever()
```

Then use `server_url = http://localhost:8765/myproject`.

---

## CI workflow example

Run this on your main branch, where snapshots are authoritative:

```yaml
# .github/workflows/ci.yml (relevant steps)

- name: Run test suite
  run: pytest --cov=mypackage --cov-context=test

- name: Build covtest snapshot
  run: covtest process

- name: Upload snapshot
  run: covtest upload
  env:
    COVTEST_URL: ${{ vars.COVTEST_URL }}
    COVTEST_TOKEN: ${{ secrets.COVTEST_TOKEN }}
```

`covtest process` only saves when the working tree is clean, so make sure the job doesn't modify tracked files before it, and that `.coverage` and `.covtest/` are in `.gitignore`.

Feature-branch CI can skip the upload and only download: `covtest predict` finds the snapshot of the nearest ancestor commit that main has published.

---

## Developer workflow

On a fresh checkout:

```bash
git clone https://github.com/myorg/myrepo
cd myrepo
pip install -e ".[dev]"
export COVTEST_URL=https://covtest.example.com/myproject   # or set it in covtest.ini

# Edit some files, then:
pytest -p covtest.predict
```

The snapshot is pulled from the server the first time it is needed.
