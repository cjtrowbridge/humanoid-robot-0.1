#!/usr/bin/env bash
# Build the robot executable for the selected Go target.
# Check the checkout and block compilation when governance fails.
set -eu
cd -- "$(dirname -- "$0")/.."
python3 scripts/bootstrap.py
mkdir -p .agentic-pipelines/bin
python=python3
if test -x .agentic-pipelines/venv/bin/python; then
    python=.agentic-pipelines/venv/bin/python
fi
if ! command -v go >/dev/null && test -x .agentic-pipelines/go/bin/go; then
    export PATH="$PWD/.agentic-pipelines/go/bin:$PATH"
fi
target_os=$(go env GOOS)
target_arch=$(go env GOARCH)
output=.agentic-pipelines/bin/robot
if [[ "$target_os/$target_arch" != "$(go env GOHOSTOS)/$(go env GOHOSTARCH)" ]]; then
    output="$output-$target_os-$target_arch"
fi
unset GOOS GOARCH
exec "$python" agentic-pipelines/scripts/governed_build.py --repo-root . -- env GOOS="$target_os" GOARCH="$target_arch" go build -o "$output" ./robot
