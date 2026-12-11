#!/usr/bin/env bash
# Execute inside the isolated Ubuntu x86_64 replay container after CBMC and apt prerequisites.
set -euxo pipefail
test "$(uname -m)" = x86_64
export PATH="/root/.cargo/bin:$PATH"
export RUSTUP_HOME=/work/rustup-replay
export RUSTUP_TOOLCHAIN=nightly-2026-02-05
export CARGO_NET_GIT_FETCH_WITH_CLI=true
export CARGO_BUILD_JOBS=4
export RUSTUP_AUTO_INSTALL=0
stage=/work/rust-dist-replay
prefix="$RUSTUP_HOME/toolchains/$RUSTUP_TOOLCHAIN-x86_64-unknown-linux-gnu"
mkdir -p "$stage" "$prefix"
cd "$stage"
manifest=https://static.rust-lang.org/dist/2026-02-05/channel-rust-nightly.toml
curl -fL --retry 2 "$manifest" -o channel.toml
curl -fL --retry 2 "$manifest.sha256" -o channel.sha256
echo "$(cut -d ' ' -f 1 channel.sha256)  channel.toml" | sha256sum -c -
python3 - <<'PY' > components.tsv
import tomllib
with open("channel.toml", "rb") as file:
    channel = tomllib.load(file)
assert channel["date"] == "2026-02-05"
for name in ("rustc", "cargo", "rust-std", "rust-src", "rustc-dev", "llvm-tools-preview", "rustfmt-preview"):
    targets = channel["pkg"][name]["target"]
    target = targets.get("x86_64-unknown-linux-gnu", targets.get("*"))
    print(target["xz_hash"], target["xz_url"])
PY
cat components.tsv
export stage
xargs -P 4 -n 2 bash -ec '
    hash=$1
    url=$2
    archive="${url##*/}"
    if ! echo "$hash  $archive" | sha256sum -c -; then
        curl -fL --retry 3 "$url" -o "$archive"
        echo "$hash  $archive" | sha256sum -c -
    fi
    tar -xf "$archive" -C "$stage"
' _ < components.tsv
while read -r hash url; do
    archive="${url##*/}"
    bash "${archive%.tar.xz}/install.sh" --prefix="$prefix" --disable-ldconfig
done < components.tsv
rustc -vV
cargo -V
cbmc --version
cd /work/kani
test "$(git rev-parse HEAD)" = 152c6a8c875d9886a67e229247b4826d6105ccfd
cargo build-dev -- --locked
cd "$stage"
git clone --depth 1 --branch rel-4.0.1 https://github.com/arminbiere/kissat kissat-4.0.1
cd kissat-4.0.1
git rev-parse HEAD
./configure --safe
make -j 4 kissat
install build/kissat /usr/local/bin/kissat
kissat --version
cd /work/kani
dpkg-query -W -f='${Package}\t${Version}\n' > /replay/logs/toolchain-packages.tsv
sha256sum "$(command -v cbmc)" "$(command -v goto-instrument)" "$(command -v kissat)" "$(rustup which rustc)" "$(rustup which cargo)" target/kani/bin/kani-compiler target/kani/bin/kani-driver
scripts/kani --version
scripts/kani verify-std -Z unstable-options --help
scripts/kani list -Z unstable-options --help
