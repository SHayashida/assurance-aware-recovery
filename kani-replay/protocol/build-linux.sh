#!/usr/bin/env bash
set -euxo pipefail
export DEBIAN_FRONTEND=noninteractive
export PATH="/root/.cargo/bin:$PATH"
uname -a
cat /etc/os-release
test "$(uname -m)" = x86_64
apt-get update
apt-get install -y --no-install-recommends ca-certificates curl git build-essential pkg-config python3 clang cmake bison flex zlib1g-dev libssl-dev minisat
curl -fL --retry 2 https://github.com/diffblue/cbmc/releases/download/cbmc-6.10.0/ubuntu-24.04-cbmc-6.10.0-Linux.deb -o /tmp/cbmc.deb
echo 'd716c219c5318a54f5298f9d5f66766d599e2e37bede33224437a8ad487fc504  /tmp/cbmc.deb' | sha256sum -c -
apt-get install -y /tmp/cbmc.deb
cbmc --version
curl -fL --retry 2 https://static.rust-lang.org/rustup/dist/x86_64-unknown-linux-gnu/rustup-init -o /tmp/rustup-init
chmod +x /tmp/rustup-init
/tmp/rustup-init -y --no-modify-path --default-toolchain none
mkdir -p /work/kani
git init /work/kani
git -C /work/kani fetch --depth=1 https://github.com/model-checking/kani 152c6a8c875d9886a67e229247b4826d6105ccfd
git -C /work/kani checkout --detach FETCH_HEAD
cd /work/kani
test "$(git rev-parse HEAD)" = 152c6a8c875d9886a67e229247b4826d6105ccfd
rustup toolchain install nightly-2026-02-05 -c llvm-tools,rustc-dev,rust-src,rustfmt
rustc -vV
cargo -V
rustup component list --installed
export CARGO_NET_GIT_FETCH_WITH_CLI=true
export CARGO_BUILD_JOBS=4
cargo build-dev -- --locked
dpkg-query -W -f='\${Package}\t\${Version}\n' > /replay/logs/toolchain-packages.tsv
sha256sum "$(command -v cbmc)" "$(command -v goto-instrument)" "$(rustup which rustc)" target/kani/bin/kani-compiler target/kani/bin/kani-driver
scripts/kani --version
scripts/kani verify-std -Z unstable-options --help
