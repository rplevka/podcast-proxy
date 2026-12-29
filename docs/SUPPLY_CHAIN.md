# CI/CD and supply-chain controls

This repository follows the organization-wide CI/CD and supply-chain baseline.
All changes reach `main` through pull requests with required checks enforced,
and deployment runs only from a protected GitHub environment.

## Pipeline

- `CI/CD` (`.github/workflows/ci.yml`) runs on pull requests, pushes to `main`,
  version tags, a daily schedule, and manual dispatch.
- Required checks cover lint (`ruff`), typecheck (`mypy`), dependency hygiene
  (`deptry`), frozen lockfile verification, tests on Python 3.11 and 3.13,
  secret scanning (`gitleaks`), filesystem scanning (`trivy`), OSV dependency
  scanning, CodeQL for Python and Actions, and container image scanning.
- Images are built only after all checks pass. The candidate image is scanned
  with `trivy` before its tags are promoted in GHCR.
- The deploy job uses the protected `production` environment and triggers the
  Portainer updater webhook. Deployment credentials are not available to
  dependency-install, build, test, or pull-request jobs.

## Dependencies

- Runtime and development dependencies are declared in `pyproject.toml` and
  pinned with hashes and upload times in `uv.lock`.
- CI and image builds use frozen installs (`uv sync --frozen`, `uv lock --check`).
- The 7-day release-age gate is configured with `[tool.uv] exclude-newer` and
  validated by `.github/scripts/check_python_age.py`.
- Dependabot updates Python, GitHub Actions, and Docker dependencies daily with
  a 7-day cooldown. Minor and patch updates are grouped, major updates stay
  separate, and pull requests auto-rebase and auto-merge after required checks.
  After a Dependabot merge, the workflow triggers the main publish-and-deploy
  pipeline explicitly so production receives the merged update.
- Unused or undeclared dependencies are caught by `deptry`.
- All third-party Actions are pinned to full commit SHAs and Docker base images
  are pinned by digest.

## Exceptions

No standing exceptions. Any temporary security exception must name an owner,
scope, and expiry date here.

| Package | Advisory | Scope | Owner | Expires |
| --- | --- | --- | --- | --- |
| None | None | None | None | None |
