#!/usr/bin/env bash
# Separate, explicitly labeled test of the predecessor's own toolchain pin.
set -euxo pipefail
test "$(uname -sm)" = 'Linux x86_64'
export RUSTUP_HOME=/work/rustup-upstream
export RUSTUP_TOOLCHAIN=nightly-2025-11-25
export RUSTUP_AUTO_INSTALL=0
export CARGO_NET_GIT_FETCH_WITH_CLI=true CARGO_BUILD_JOBS=4 PYTHONDONTWRITEBYTECODE=1
export PATH="/work/cbmc-6.8/usr/bin:/root/.cargo/bin:$PATH"

stage=/work/rust-dist-upstream
mkdir -p "$stage"
cd "$stage"
fetch() {
    if ! echo "$2  $3" | sha256sum --status -c; then
        curl -fL --retry 2 "$1" -o "$3.part"
        echo "$2  $3.part" | sha256sum -c -
        mv "$3.part" "$3"
    fi
}
fetch https://github.com/diffblue/cbmc/releases/download/cbmc-6.8.0/ubuntu-24.04-cbmc-6.8.0-Linux.deb \
    5c38bc8da449566b6ad1c8275b2f8119b86dfb7a965cb8a0505a0b4688647eb0 cbmc.deb
dpkg-deb -x cbmc.deb /work/cbmc-6.8
test "$(cbmc --version | cut -d ' ' -f 1)" = 6.8.0
fetch https://static.rust-lang.org/dist/2025-11-25/channel-rust-nightly.toml \
    dd106e96548738d3d31261cbb7c3844101adf0d00640cf764c6952a6f03aac7a channel.toml
python3 - <<'PY' > components.tsv
import tomllib
with open("channel.toml", "rb") as file:
    channel = tomllib.load(file)
assert channel["date"] == "2025-11-25"
for name in ("rustc", "cargo", "rust-std", "rust-src", "rustc-dev", "llvm-tools-preview", "rustfmt-preview"):
    targets = channel["pkg"][name]["target"]
    target = targets.get("x86_64-unknown-linux-gnu", targets.get("*"))
    print(target["xz_hash"], target["xz_url"])
PY
cat components.tsv
export stage
xargs -P 4 -n 2 bash -ec '
    archive="${2##*/}"
    if ! echo "$1  $archive" | sha256sum --status -c; then
        curl -fL --retry 2 "$2" -o "$archive.part"
        echo "$1  $archive.part" | sha256sum -c -
        mv "$archive.part" "$archive"
    fi
    tar -xf "$archive" -C "$stage"
' _ < components.tsv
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
rustc -vV
cargo -V
cbmc --version
kissat --version

cd /work
if [[ ! -d kani-upstream/.git ]]; then
    git init kani-upstream
fi
cd kani-upstream
revision=d4df833c8f8f18e632e7b0a7945bb2161f708990
if ! git cat-file -e "$revision^{commit}"; then
    git fetch --depth=1 https://github.com/model-checking/kani.git "$revision"
fi
git checkout --detach "$revision"
test "$(git rev-parse HEAD)" = "$revision"
git submodule update --init --depth 1 charon
test "$(git -C charon rev-parse HEAD)" = 30cab88265206f4fa849736e704983e39a404d96
cargo build-dev -- --locked
sha256sum "$(command -v cbmc)" "$(command -v goto-instrument)" "$(rustup which rustc)" \
    "$(rustup which cargo)" target/kani/bin/kani-compiler target/kani/bin/kani-driver
scripts/kani --version
scripts/kani verify-std -Z unstable-options --help
scripts/kani list -Z unstable-options --help
