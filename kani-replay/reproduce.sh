#!/usr/bin/env bash
# Execute within the documented Linux x86_64 container.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$root"
export PATH="/root/.cargo/bin:$PATH"
export RUSTUP_HOME="${RUSTUP_HOME:-/work/rustup-bulk}"
export RUSTUP_AUTO_INSTALL=0
export PYTHONDONTWRITEBYTECODE=1
export CARGO_BUILD_JOBS="${CARGO_BUILD_JOBS:-5}"
export CARGO_NET_GIT_FETCH_WITH_CLI=true
if [[ "${1:-}" == provision ]] && ! command -v python3 >/dev/null; then
    test "$(uname -sm)" = 'Linux x86_64'
    test "$(id -u)" = 0
    . /etc/os-release
    test "$ID:$VERSION_ID" = ubuntu:24.04
    mkdir -p "$root/logs"
    python_log=$(mktemp "$root/logs/bootstrap-python.XXXXXX")
    printf 'Python provisioning log %s\n' "$python_log"
    (
        date -u +%FT%TZ
        trap 'code=$?; printf "Python provisioning exit code: %s\n" "$code"; date -u +%FT%TZ; exit "$code"' EXIT
        set -x
        export DEBIAN_FRONTEND=noninteractive
        timeout 600 apt-get update
        timeout 600 apt-get install -y --no-install-recommends python3
        python3 --version
        sha256sum "$(readlink -f "$(command -v python3)")"
    ) > "$python_log" 2>&1
fi
exec python3 "$root/protocol/pipeline.py" "$@"
