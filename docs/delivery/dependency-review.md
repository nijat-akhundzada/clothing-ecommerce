# Dependency review

Date: 2026-12-08. Baseline: `e2ee7112a4d792f2b39b1f88f5f0a3914fc96196`. AI-assisted technical review for team confirmation.

## Python

The [manifest](../../backend/pyproject.toml) declares 12 dependencies including development tools; the binary extra adds psycopg-binary. [uv.lock](../../backend/uv.lock) contains 32 external distributions from PyPI. Versions below are locked versions; license identifiers were checked against official PyPI project metadata (where release-specific metadata was inaccessible, project-level metadata was used; exact-release license text should be confirmed before redistribution).

| Package / registry | Locked version | Declared license |
|---|---|---|
| [django](https://pypi.org/project/django/) | 5.2.20 | BSD-3-Clause |
| [djangorestframework](https://pypi.org/project/djangorestframework/) | 3.18.3 | BSD-3-Clause |
| [djangorestframework-simplejwt](https://pypi.org/project/djangorestframework-simplejwt/) | 5.5.1 | MIT |
| [django-cors-headers](https://pypi.org/project/django-cors-headers/) | 4.9.0 | MIT |
| [django-unfold](https://pypi.org/project/django-unfold/) | 0.110.1 | MIT |
| [drf-spectacular](https://pypi.org/project/drf-spectacular/) | 0.30.0 | BSD-3-Clause |
| [psycopg](https://pypi.org/project/psycopg/) | 3.3.9 | LGPL-3.0-only |
| [psycopg-binary](https://pypi.org/project/psycopg-binary/) | 3.3.9 | LGPL-3.0-only |
| [pillow](https://pypi.org/project/pillow/) | 13.0.0 | MIT-CMU |
| [pytest](https://pypi.org/project/pytest/) | 9.2.0 | MIT |
| [pytest-django](https://pypi.org/project/pytest-django/) | 4.14.0 | BSD-3-Clause |
| [pytest-cov](https://pypi.org/project/pytest-cov/) | 7.1.0 | MIT |
| [ruff](https://pypi.org/project/ruff/) | 0.17.6 | MIT |

## JavaScript

The [manifest](../../frontend/package.json) and [npm lockfile](../../frontend/package-lock.json) identify 11 direct dependencies and 451 external lockfile entries, including optional platform variants. All 451 entries declare license metadata. The direct packages are:

| Package | Locked version | License |
|---|---|---|
| next | 16.5.0 | MIT |
| react | 19.3.1 | MIT |
| react-dom | 19.3.1 | MIT |
| @tailwindcss/postcss | 4.3.5 | MIT |
| @types/node | 22.20.7 | MIT |
| @types/react | 19.3.3 | MIT |
| @types/react-dom | 19.3.0 | MIT |
| eslint | 9.39.5 | MIT |
| eslint-config-next | 16.5.0 | MIT |
| tailwindcss | 4.3.5 | MIT |
| typescript | 5.9.3 | Apache-2.0 |

Source: lockfile registry.npmjs.org resolved URLs and license fields. This is registry/lockfile evidence, not an independent audit of every package's license file. Successful locked installation/build in [CI](https://github.com/nijat-akhundzada/clothing-ecommerce/actions/runs/47924151868) supports dependency existence and compatibility.

## Obligations and scope

MIT, BSD, MIT-CMU and Apache licenses generally permit local use; preserve applicable copyright, license and notice text when redistributing. LGPL applies to Psycopg and binary/libvips components in optional sharp packages; review corresponding source, notices and replacement/relinking obligations before distributing binaries/images. MPL-2.0 appears in axe-core and lightningcss; preserve applicable file-level source obligations when distributing modifications. caniuse-lite declares CC-BY-4.0; retain attribution where required. Other npm lockfile identifiers include ISC, 0BSD, BlueOak-1.0.0, Python-2.0 and CC0-1.0.

Infrastructure tools and base images are separately sourced through the committed Dockerfiles, Compose and workflow/pre-commit configuration; they and bundled OS libraries have their own licenses. This review covers declared application dependencies and npm lockfile metadata, not a full image SBOM, all Python transitive license texts, or infrastructure redistribution audit. No dependency is changed here. No blanket legal clearance or claim of human sign-off is made. Before distribution, verify exact-version license files and bundled third-party notices. Team reviewer should confirm the findings and remaining scope.
