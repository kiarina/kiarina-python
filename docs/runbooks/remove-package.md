# Remove a Package

Procedure for removing a namespace package from the uv workspace, and from PyPI when the owner asks for it.

## Key points

- Before removing, search the other repositories that use kiarina (kiari, kiari-plugins, and the owner's applications) for the package name and its import path. Remove a package only when nothing uses it, or when the owner decides to.
- Every released version of the `kiarina` meta-package keeps depending on the package. Release a `kiarina` version without it **before** deleting the project from PyPI; otherwise `pip install kiarina` fails until the next release.
- Deleting a PyPI project cannot be undone, and the name may not be registerable again. Do it only when the owner asks for it. Leaving the project on PyPI without new versions is the default.

## Procedure

Here is an example where the package name is `old-package-name`.

### 1. Remove the package and its references

```sh
git rm -r packages/old-package-name
rm -rf packages/old-package-name   # ignored caches (.pytest_cache, __pycache__) stay behind otherwise
```

Remove the package from every place [Add New Package](add-new-package.md) added it:

- root `pyproject.toml`: `[tool.uv.workspace].members`, `[tool.uv.sources]`, `[tool.mypy]`, and `[tool.coverage.run]`
- `packages/kiarina/pyproject.toml`: the dependency, and keywords that only the package needed
- `packages/kiarina/README.md`: the `Required Dependencies` table
- root `README.md`: the `Packages` table
- root `vscode.code-workspace`: the `folders` entry

If the package was the only user of a test service, also remove the service from `docker-compose.yaml`, from `services` of `ci.yml`, `dependency-update.yml`, and `release-pypi.yml` in `.github/workflows/`, and its URL from `[env]` in `mise.toml`.

Then check that nothing is left, and update the lock file.

```sh
git grep -i old-package-name -- ':!*CHANGELOG.md'
uv lock
```

### 2. Record the removal

Add a `### Removed` entry to the `Unreleased` section of the root `CHANGELOG.md` and of `packages/kiarina/CHANGELOG.md`, with the reason and what users should do instead. For example:

```markdown
### Removed
- **old-package-name**: Package removed from monorepo. ...
```

### 3. Verify and push

```sh
uv sync --all-packages --all-extras --all-groups
make
```

Commit and push. Run the `Dependency Update` workflow by hand (`gh workflow run dependency-update.yml`) when the removal is meant to unblock it.

### 4. Release the meta-package

Release as described in [Release](release.md). The `kiarina` meta-package is always part of a release, so the new version no longer depends on the removed package. Check in a clean environment that it installs without it:

```sh
uv venv /tmp/kiarina-check
uv pip install --python /tmp/kiarina-check/bin/python --refresh "kiarina==<version>"
uv pip list --python /tmp/kiarina-check/bin/python
```

### 5. Delete the PyPI project (only when the owner asks)

PyPI has no API for deleting a project; use the web UI at `https://pypi.org/manage/project/old-package-name/settings/`.

- Signing in is the owner's job. From a browser PyPI has not seen, it sends a confirmation email (subject "Unrecognized login to your PyPI account") and waits until the link in it is opened in the same browser.
- The delete dialog asks for seven acknowledgement checkboxes and the project name.

Confirm the deletion: both `https://pypi.org/simple/old-package-name/` and `https://pypi.org/pypi/old-package-name/json` return 404.
