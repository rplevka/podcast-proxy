#!/usr/bin/env python3
"""Fail when a locked Python package was released inside the quarantine window.

The lockfile produced by uv records the upload time of every sdist and wheel.
The release age of a package version is the earliest artifact upload time.
"""

import argparse
import sys
import tomllib
from datetime import datetime, timedelta, timezone
from pathlib import Path


def parse_timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def release_times(lockfile: Path) -> list[tuple[str, str, datetime]]:
    data = tomllib.loads(lockfile.read_text())
    releases: list[tuple[str, str, datetime]] = []
    for package in data.get("package", []):
        name = package.get("name")
        version = package.get("version")
        if not name or not version:
            continue
        artifacts = []
        if "sdist" in package:
            artifacts.append(package["sdist"])
        artifacts.extend(package.get("wheels", []))
        times = [
            parse_timestamp(artifact["upload-time"])
            for artifact in artifacts
            if artifact.get("upload-time")
        ]
        if times:
            releases.append((name, version, min(times)))
    return releases


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lockfile", default="uv.lock")
    parser.add_argument("--days", type=int, default=7)
    args = parser.parse_args()

    lockfile = Path(args.lockfile)
    if not lockfile.exists():
        print(f"[age-gate] lockfile not found: {lockfile}", file=sys.stderr)
        return 1

    cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
    releases = release_times(lockfile)
    too_new = [(name, version, uploaded) for name, version, uploaded in releases if uploaded > cutoff]

    print(f"[age-gate] checked {len(releases)} locked packages against {args.days}d quarantine")
    if too_new:
        print(f"[age-gate] FAIL: {len(too_new)} package version(s) are younger than {args.days}d", file=sys.stderr)
        for name, version, uploaded in sorted(too_new, key=lambda item: item[2], reverse=True):
            print(f"  - {name}=={version} uploaded {uploaded.isoformat()}", file=sys.stderr)
        return 1

    print("[age-gate] pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
