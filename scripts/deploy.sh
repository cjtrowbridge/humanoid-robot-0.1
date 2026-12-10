#!/usr/bin/env bash
# Enter the host bootstrap before the canonical robot action.
# Finish with a read-only sample of the robot's UPS while deployment is deferred.
set -eu
trap 'echo "Robot pipeline interrupted." >&2; exit 130' INT
cd -- "$(dirname -- "$0")/.."
echo "Checking pipeline prerequisites..."
python3 scripts/bootstrap.py
echo "Deployment deferred. Reading UPS telemetry from pi5robot..."
exec ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=5 \
    -o ServerAliveInterval=5 -o ServerAliveCountMax=2 pi5robot python3 - < scripts/telemetry.py
