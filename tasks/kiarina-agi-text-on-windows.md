# Make kiarina-agi-text work on Windows

## Background

Found on Windows 11 (Japanese locale, Python 3.13) on 2026-12-24, while fixing the temporary directory cleanup of the `codex` chat provider (2.50.1). Ten `kiarina-agi-text` tests fail there, before and after that fix. Two of the causes are in the product, not in the tests.

## Product bugs

- **The local asset repository rejects every path.** `is_valid_uri` in `kiarina-agi-file` puts `user_data_dir` and `user_cache_dir` into a regular expression without escaping. `C:\Users\...` is an invalid pattern (`incomplete escape \U`), so every call raises `PermissionError: Access to the asset is not allowed`. This fails seven tests in `tests/chat_provider_impl/proxy/test_proxy_round_trip.py`. A likely fix is to pass the template variables through `re.escape` in `is_valid_uri`.
- **The `codex` provider reads Codex's files in the locale encoding.** With cp932, `create_model_catalog.py` fails on `models_cache.json` with `UnicodeDecodeError`, so no request starts. `create_config_overrides.py` (`config.toml`) and `_list_models` in `codex_chat_provider.py` (`subprocess.run(text=True)`) also name no encoding. Read them as UTF-8. Python 3.15 and `PYTHONUTF8=1` are not affected, because UTF-8 is the default there. No test covers this.

## Tests that assume POSIX paths

- `codex/_operations/test_create_config_overrides.py::test_create_config_overrides`: expects `/` in the catalog path.
- `codex/_operations/test_find_codex_bin.py::test_path_without_bundle` and `test_provider_without_bundle`: `shutil.which` returns `codex.EXE`, and the tests expect `codex.exe`.

## To do

- Agree on the change with the owner, then fix the two bugs with tests that also fail on Linux (a path with `\U`, and a non-ASCII `models_cache.json` read under a non-UTF-8 locale).
- Fix the three tests.
- Look for the same patterns in the other packages. Only `kiarina-agi-text` was tested on Windows.
- When the tests pass, remove "Known failures" from [Development Flow](../docs/playbooks/development-flow.md).
