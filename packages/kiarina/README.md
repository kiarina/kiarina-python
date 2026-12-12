# kiarina

[![Python](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/downloads/)
[![PyPI version](https://badge.fury.io/py/kiarina.svg)](https://badge.fury.io/py/kiarina)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/kiarina/kiarina-python/blob/main/LICENSE)

> [!NOTE] What is this?
> A meta-package for installing the packages in the `kiarina` namespace together.

## Dependencies

### Required Dependencies

The minimum versions are in `pyproject.toml`; each release raises them.

| Package | License |
| --- | --- |
| [kiarina-agi-audio](https://pypi.org/project/kiarina-agi-audio/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-agi-base](https://pypi.org/project/kiarina-agi-base/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-agi-data](https://pypi.org/project/kiarina-agi-data/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-agi-data-builder](https://pypi.org/project/kiarina-agi-data-builder/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-agi-file](https://pypi.org/project/kiarina-agi-file/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-agi-flow](https://pypi.org/project/kiarina-agi-flow/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-agi-image](https://pypi.org/project/kiarina-agi-image/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-agi-runner](https://pypi.org/project/kiarina-agi-runner/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-agi-text](https://pypi.org/project/kiarina-agi-text/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-agi-tool](https://pypi.org/project/kiarina-agi-tool/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-agi-video](https://pypi.org/project/kiarina-agi-video/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-currency](https://pypi.org/project/kiarina-currency/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-i18n](https://pypi.org/project/kiarina-i18n/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-lib-anthropic](https://pypi.org/project/kiarina-lib-anthropic/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-lib-cloudflare](https://pypi.org/project/kiarina-lib-cloudflare/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-lib-cloudflare-d1](https://pypi.org/project/kiarina-lib-cloudflare-d1/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-lib-firebase](https://pypi.org/project/kiarina-lib-firebase/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-lib-firebase-firestore](https://pypi.org/project/kiarina-lib-firebase-firestore/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-lib-firebase-rtdb](https://pypi.org/project/kiarina-lib-firebase-rtdb/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-lib-google](https://pypi.org/project/kiarina-lib-google/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-lib-openai](https://pypi.org/project/kiarina-lib-openai/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-lib-redis](https://pypi.org/project/kiarina-lib-redis/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-lib-redisearch](https://pypi.org/project/kiarina-lib-redisearch/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-lib-slack](https://pypi.org/project/kiarina-lib-slack/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-utils-app](https://pypi.org/project/kiarina-utils-app/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-utils-common](https://pypi.org/project/kiarina-utils-common/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |
| [kiarina-utils-file](https://pypi.org/project/kiarina-utils-file/) | [MIT](https://github.com/kiarina/kiarina-python/blob/main/LICENSE) |

### Optional Dependencies

The `all` Extra installs the following packages with their own `all` Extra enabled.

- [kiarina-agi-audio](https://pypi.org/project/kiarina-agi-audio/)
- [kiarina-agi-data-builder](https://pypi.org/project/kiarina-agi-data-builder/)
- [kiarina-agi-file](https://pypi.org/project/kiarina-agi-file/)
- [kiarina-agi-image](https://pypi.org/project/kiarina-agi-image/)
- [kiarina-agi-text](https://pypi.org/project/kiarina-agi-text/)
- [kiarina-agi-video](https://pypi.org/project/kiarina-agi-video/)

## Installation

```bash
pip install kiarina
```

To install every optional dependency of the packages above:

```bash
pip install "kiarina[all]"
```
