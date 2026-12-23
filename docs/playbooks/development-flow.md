# Development Flow

Process from receiving development or fix requests through development, testing, and pushing to `main`.

### Receiving Tasks

Determine if it's a request for new feature development.
- Examples: "Please add ~", "Please improve ~", "Please fix ~", etc.

Accurately understand the request content.
- If the request is unclear, confirm the details.

---

### Design, Implementation, and Testing

Consider the design of the new feature based on the request.
- Consider consistency with existing features.
- Aim for a design with low cognitive load.

Implement tests.

Execute the following to run Lint (auto fix), Format, Type Check, and Test, and confirm there are no issues.
`cd packages/$package_name && make check`

Run tests for all packages and confirm there are no issues.
`mise run ci`

Commit directly to `main` and push. The ruleset on `main` asks for a pull request and passing checks, and the owner's push bypasses it, so nothing stops a broken push. Check the CI run of the pushed commit.

---

### Makefile Style

Keep `.PHONY` entries on one line by default.

If the line needs to be split, do not group the entries. Write each `.PHONY` immediately before its target.

For pytest marker usage, see [Pytest Markers](pytest-markers.md).

```make
.PHONY: image_generation_provider_openai_test
image_generation_provider_openai_test:
	mise run test --costly --path tests/image_generation_provider_impl/openai

.PHONY: image_generation_model_test
image_generation_model_test:
	mise run test --costly --path tests/image_generation_model
```

---

### Updating CHANGELOG.md

For changes to features published on PyPI, record them in the CHANGELOG.md of the target sub project, meta project, and root project.

- Update the sub project's CHANGELOG.md: `packages/{package_name}/CHANGELOG.md`
  - Record detailed update content
- Update the meta package project's CHANGELOG.md: `packages/kiarina/CHANGELOG.md`
  - Record one line concisely for each item
- Update the root project's CHANGELOG.md: `CHANGELOG.md`
  - Record one line concisely for each item

Commit and push the CHANGELOG.md updates.

---

### Dependency Updates

The `Dependency Update` workflow runs every day. When a new `uv.lock` passes the CI checks, it opens or updates the `chore/update-dependencies` pull request.

**Merging.** The CI run of the pull request can stop at `action_required` until it is approved on GitHub. The ruleset on `main` requires the pull request to be up to date. When `main` has moved on, run `gh pr update-branch <number>`, wait for the checks to pass, and squash-merge. Do not merge with `--admin`. When `main` already has a newer `uv.lock`, close the pull request.

**Fixing a failed run.** A failed run leaves the pull request as it was, so check the runs too (`gh run list --workflow "Dependency Update"`).

1. Run `make upgrade` to reproduce the update.
2. Lint every package separately. `mise run lint` and `mise run ci` stop at the first package that fails, which hides the failures in the others:

   ```bash
   mise run package:list | xargs -n 1 mise run lint
   ```

3. Fix the errors and commit them together with `uv.lock`. A `# type: ignore` can become unused, or a new one necessary, only with the new versions.

When a dependency starts to ship `py.typed` but leaves its functions untyped, mypy reports `no-untyped-call` at every call. Add the module to `untyped_calls_exclude` in the root `pyproject.toml` instead of ignoring each line.

---

### Working on Windows

Checked on Windows 11 with Git Bash and without mise (2026-12-24). CI runs only on Linux, so run the tests of code that handles processes, files, or paths on Windows too.

- **Without mise**, run what the tasks in `.mise/tasks/` run. After `uv sync --frozen --python 3.13 --all-packages --all-extras --all-groups`, call `.venv/Scripts/ruff`, `.venv/Scripts/mypy`, and `.venv/Scripts/pytest` on the same paths.
- **Test assets.** `test-assets:download` needs `jq`. Without it, download `kiarina-python-assets-v1.tar.zst` from the [test-assets](https://github.com/kiarina/test-assets) release and extract it into `tests/assets/` with `C:/Windows/System32/tar.exe --strip-components=1 -xf`. Without the assets, many tests stop with fixture errors.
- **Reruns.** `mise run test` retries a failed test up to three times (`tests/.pytest-args`). When you look for a race, run pytest without `--reruns`.
- **Deep folders.** A clone in a deep folder fails with `Filename too long`. Clone with `-c core.longpaths=true`.
- **Known failures.** Ten `kiarina-agi-text` tests fail on Windows. See [Make kiarina-agi-text work on Windows](../../tasks/kiarina-agi-text-on-windows.md).
