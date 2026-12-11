#!/usr/bin/env bash
# Use the verified, extracted Rust distribution archives from recover-linux.sh.
# Copy component payloads in bulk to avoid emulating per-file shell commands.
set -euxo pipefail
export PATH="/root/.cargo/bin:$PATH"
export RUSTUP_HOME=/work/rustup-bulk
export RUSTUP_TOOLCHAIN=nightly-2026-02-05
export RUSTUP_AUTO_INSTALL=0
export CARGO_NET_GIT_FETCH_WITH_CLI=true
export CARGO_BUILD_JOBS=5
test "$(uname -sm)" = 'Linux x86_64'
cd /work/rust-dist-replay
echo 'be10e511e6ee820b1bbe6a3ad0f1e8eb5b1a50519ab13422392e3e851830bec6  channel.toml' | sha256sum -c -
prefix="$RUSTUP_HOME/toolchains/$RUSTUP_TOOLCHAIN-x86_64-unknown-linux-gnu"
mkdir -p "$prefix"
while read -r hash url; do
    archive="${url##*/}"
    echo "$hash  $archive" | sha256sum -c -
    dir="${archive%.tar.xz}"
    while IFS= read -r component; do
        for payload in "$dir/$component/"*; do
            if [[ "${payload##*/}" != manifest.in ]]; then
                cp -a "$payload" "$prefix/"
            fi
        done
    done < "$dir/components"
done < components.tsv
rustup which rustc
rustc -vV
cargo -V
cbmc --version
if [[ "${1:-}" == --stage-only ]]; then
    exit 0
fi

cd /work/kani
test "$(git rev-parse HEAD)" = 152c6a8c875d9886a67e229247b4826d6105ccfd
cargo build-dev -- --locked
dpkg-query -W -f='${Package}\t${Version}\n' > /replay/logs/toolchain-packages.tsv
sha256sum "$(command -v cbmc)" "$(command -v goto-instrument)" "$(rustup which rustc)" \
    "$(rustup which cargo)" target/kani/bin/kani-compiler target/kani/bin/kani-driver
scripts/kani --version
scripts/kani verify-std -Z unstable-options --help
scripts/kani list -Z unstable-options --help
