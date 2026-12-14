#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Fail when this repo pins a Node.js version instead of the shared expression.

Every actions/setup-node step must set:

    node-version: ${{ inputs.node_version || vars.NODE_VERSION || '24' }}

A node_version input must not set a non-empty default. GitHub applies that
default before the expression runs, so vars.NODE_VERSION is never read.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

EXPECTED = "${{ inputs.node_version || vars.NODE_VERSION || '24' }}"
WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"

SETUP_NODE = re.compile(r"uses:\s+actions/setup-node(?:@|\s|$)")
NODE_VERSION_VALUE = re.compile(r"^(\s*)node-version:\s*(.*?)(\s+#.*)?$")
NODE_VERSION_KEY = re.compile(r"^(\s*)node_version:\s*(#.*)?$")
DEFAULT_LINE = re.compile(r"^(\s*)default:\s*(.*?)(\s+#.*)?$")
STEP_START = re.compile(r"^\s*-\s+\S")


def empty_default(raw: str) -> bool:
    return raw.strip().strip("\"'") == ""


def check(path: Path) -> list[str]:
    errors: list[str] = []
    lines = path.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        key = NODE_VERSION_KEY.match(line)
        if key:
            indent = len(key.group(1))
            for follow in lines[index + 1 :]:
                if follow.strip() == "" or follow.lstrip().startswith("#"):
                    continue
                leading = len(follow) - len(follow.lstrip(" "))
                if leading <= indent:
                    break
                default = DEFAULT_LINE.match(follow)
                if default and not empty_default(default.group(2)):
                    errors.append(
                        f"{path}:{index + 1}: node_version input sets default "
                        f"{default.group(2).strip()!r}; leave it unset so "
                        "vars.NODE_VERSION is reached"
                    )
                    break

        if not SETUP_NODE.search(line):
            continue
        found = False
        for offset, follow in enumerate(lines[index + 1 : index + 16], start=1):
            if STEP_START.match(follow):
                break
            value = NODE_VERSION_VALUE.match(follow)
            if not value:
                continue
            found = True
            actual = value.group(2).strip()
            if actual != EXPECTED:
                errors.append(
                    f"{path}:{index + 1 + offset}: node-version is {actual!r}; "
                    f"expected {EXPECTED!r}"
                )
            break
        if not found:
            errors.append(f"{path}:{index + 1}: actions/setup-node has no node-version")
    return errors


def main() -> int:
    files = sorted(WORKFLOWS.glob("*.yml")) + sorted(WORKFLOWS.glob("*.yaml"))
    errors: list[str] = []
    for path in files:
        errors.extend(check(path))
    if errors:
        print(f"Node version check failed ({len(errors)}):", file=sys.stderr)
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print(f"Node version check passed ({len(files)} workflow files).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
