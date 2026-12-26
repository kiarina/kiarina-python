# Release

Procedure for releasing kiarina-python to PyPI.

This guide explains the release procedure using version 2.2.0 as an example.

## v2.2.0 Release Procedure

### 1. Update Version

Before updating versions, add release details to the `Unreleased` section of:

- Root `CHANGELOG.md`: Summary of changes for all packages
- `packages/kiarina/CHANGELOG.md`: Same summary for the `kiarina` meta-package
- `packages/<package-name>/CHANGELOG.md`: Detailed changes for each changed package

The bump tasks select packages by their own `Unreleased` section, not by the root summary. A package whose change appears only in the root and meta changelogs is not released, and the meta-package keeps its old lower bound. Before bumping, check that every package named in the root summary has its own entry (v2.42.0 nearly shipped without `kiarina-agi-data-builder`).

```sh
# Update the root, kiarina, and packages with unreleased changes
mise run pyproject:bump-version 2.2.0
```

The root project and `kiarina` meta-package are always updated. Other packages
are updated only when their `Unreleased` section contains changes. The
meta-package dependency lower bounds are also updated for those packages.

### 2. Update CHANGELOG

Replace `Unreleased` with the release version in the root and packages whose
version matches `2.2.0`:

```sh
mise run changelog:bump-version 2.2.0
```

Packages whose version does not match the release version are left unchanged.
The task fails if a selected package has no changelog content.

### 3. Review Changes
```sh
# Review changed files
git diff
```

### 4. Run CI Checks
```sh
# Ensure all CI checks pass
mise run ci
```

The steps do not depend on each other after the setup. To finish sooner, run `mise run setup`, then `mise run lint`, `mise run test --coverage`, and `mise run build` at the same time.

The tests need Docker. Where it is not running, use `mise run ci --no-docker` for the checks that do not need a service, commit the bump and push it to `main` without the tag, and create and push the tag only after the CI run of that commit has succeeded.

### 5. Commit, Tag, and Push
```sh
# Commit changes
git add .
git commit -m "chore: bump version to 2.2.0"

# Create annotated tag
git tag -s v2.2.0 -m "Release v2.2.0"

# Push the commit and the tag
git push --follow-tags
```

`git tag -s` needs a signing key. On a machine without the Git settings for it, pass them for the one command:

```sh
git -c gpg.format=ssh -c user.signingkey=~/.ssh/id_rsa.pub tag -s v2.2.0 -m "Release v2.2.0"
```

## First Release of a New Package

PyPI publication uses Trusted Publishing (OIDC), which cannot create new PyPI
projects. Before releasing a new package for the first time, register a
**pending publisher** at https://pypi.org/manage/account/publishing/ with:

| Field | Value |
| --- | --- |
| PyPI Project Name | `<new-package-name>` |
| Owner | `kiarina` |
| Repository name | `kiarina-python` |
| Workflow name | `release-pypi.yml` |
| Environment name | `pypi` |

If you forget this, the release job fails at the new package's upload with
`400 Non-user identities cannot create new projects`, after some packages may
already be uploaded. Register the pending publisher, then re-run the failed
job — `skip-existing: true` makes the re-run safe (2026-07-28, v2.20.0).

## After the Release

- Confirm the publication on the simple index (`https://pypi.org/simple/<package>/`). The JSON API (`/pypi/<package>/json`) can report the previous version for a while after the release job succeeds.
- Projects that take kiarina from the git `main` branch (kiari, kiari-plugins) lock every `kiarina-*` package to the same commit. Upgrading only some of them leaves the lock unchanged; pass every `kiarina-*` package (`uv lock -P kiarina -P kiarina-agi-text ...`). They do not wait for PyPI, but raise their `kiarina` floor only to a released version, because their release CI resolves without the git source.

## Automated Processes

When you push a tag, the `.github/workflows/release-pypi.yml` workflow in GitHub Actions automatically executes the following processes:

1. **CI Checks**: Runs lint, test, and build
2. **GitHub Release**: Automatically creates a GitHub Release with release notes
3. **Release Build**: Builds only packages whose version matches the tag
4. **PyPI Publication**: Publishes all release packages in a single operation via Trusted Publishing (OIDC)
