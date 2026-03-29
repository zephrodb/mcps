#!/usr/bin/env bash
# Run MCP read-only integration tests inside the mcp-hub container.
# Results are logged to stdout and logs/test-results.log
#
# Usage:
#   ./run_tests.sh                    # run all tests
#   ./run_tests.sh -k proxmox         # only proxmox tests
#   ./run_tests.sh -k openwrt         # only openwrt tests
#   ./run_tests.sh -k unifi           # only unifi tests
#   ./run_tests.sh -k grafana         # only grafana tests
#   ./run_tests.sh -k hub             # only hub routing tests

set -euo pipefail
cd "$(dirname "$0")"

LOGDIR="./logs"
mkdir -p "$LOGDIR"

LOGFILE="$LOGDIR/test-results.log"
: > "$LOGFILE"
TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')

CONTAINER="mcp-hub"
DOCKER="$(command -v docker || true)"

if [ -z "$DOCKER" ]; then
    echo "ERROR: docker is not installed or not in PATH." | tee -a "$LOGFILE"
    exit 1
fi

echo "============================================================" | tee -a "$LOGFILE"
echo "MCP Test Run: $TIMESTAMP" | tee -a "$LOGFILE"
echo "============================================================" | tee -a "$LOGFILE"

# Verify container is running
if ! "$DOCKER" ps --format '{{.Names}}' | grep -qx "$CONTAINER"; then
    echo "ERROR: Container '$CONTAINER' is not running." | tee -a "$LOGFILE"
    echo "Start it with: docker compose up -d mcp-hub" | tee -a "$LOGFILE"
    exit 1
fi

# Install pytest inside the container if needed
"$DOCKER" exec "$CONTAINER" pip install -q pytest 2>&1 | tee -a "$LOGFILE"

# Run tests inside container — endpoints use internal Docker network names
"$DOCKER" exec \
    -e TEST_PROXMOX_URL=http://mcp-proxmox-adv:8811 \
    -e TEST_OPENWRT_URL=http://mcp-openwrtadv:8812 \
    -e TEST_UNIFI_URL=http://mcp-unifi:3000 \
    -e TEST_GRAFANA_URL=http://192.168.0.66:8000 \
    -e TEST_HUB_URL=http://localhost:8869 \
    "$CONTAINER" \
    python -m pytest tests/test_mcp_readonly.py \
        -v \
        --tb=short \
        --no-header \
        -rA \
        "$@" 2>&1 | tee -a "$LOGFILE"

EXIT_CODE=${PIPESTATUS[0]}

echo "" | tee -a "$LOGFILE"
if [ "$EXIT_CODE" -eq 0 ]; then
    echo "ALL TESTS PASSED" | tee -a "$LOGFILE"
else
    echo "SOME TESTS FAILED (exit code: $EXIT_CODE)" | tee -a "$LOGFILE"
fi
echo "Results logged to: $LOGFILE" | tee -a "$LOGFILE"
echo "============================================================" | tee -a "$LOGFILE"

exit "$EXIT_CODE"
