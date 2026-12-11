#!/usr/bin/env bash
# Run as root in the dedicated Ubuntu x86_64 container.
set -euxo pipefail
test "$(uname -sm)" = 'Linux x86_64'
test "$(id -u)" = 0
. /etc/os-release
test "$ID:$VERSION_ID" = ubuntu:24.04
export DEBIAN_FRONTEND=noninteractive
export PATH="/root/.cargo/bin:$PATH"
export RUSTUP_HOME=/work/rustup-bulk
export RUSTUP_AUTO_INSTALL=0
work=/work
mkdir -p "$work/downloads" "$work/rust-dist-replay"
cd "$work/downloads"

fetch() {
    local url=$1 output=$2 hash=$3
    if ! echo "$hash  $output" | sha256sum --status -c; then
        curl --fail --location --retry 2 --connect-timeout 30 --max-time 300 "$url" -o "$output.part"
        echo "$hash  $output.part" | sha256sum -c -
        mv "$output.part" "$output"
    fi
    echo "$hash  $output" | sha256sum -c -
}
checkout() {
    local dir=$1 url=$2 revision=$3
    if [[ ! -d "$dir/.git" ]]; then
        git init "$dir"
    fi
    if ! git -C "$dir" cat-file -e "$revision^{commit}"; then
        git -C "$dir" fetch --depth=1 "$url" "$revision"
    fi
    if ! [[ "$(git -C "$dir" rev-parse --verify HEAD 2>/dev/null)" == "$revision" ]]; then
        git -C "$dir" checkout --detach "$revision"
    fi
    test "$(git -C "$dir" rev-parse HEAD)" = "$revision"
}

apt-get update
apt-get install -y --no-install-recommends ca-certificates curl git build-essential \
    pkg-config python3 clang cmake bison flex zlib1g-dev libssl-dev minisat
fetch https://github.com/diffblue/cbmc/releases/download/cbmc-6.10.0/ubuntu-24.04-cbmc-6.10.0-Linux.deb \
    cbmc.deb d716c219c5318a54f5298f9d5f66766d599e2e37bede33224437a8ad487fc504
apt-get install -y "$PWD/cbmc.deb"
fetch https://static.rust-lang.org/rustup/archive/1.29.3/x86_64-unknown-linux-gnu/rustup-init \
    rustup-init b1c8cb14e30889e7e2999e6b69e62d9e9b9ffc0f4df8180564d306d9680e6c55
chmod +x rustup-init
if ! command -v rustup; then
    ./rustup-init -y --no-modify-path --default-toolchain none
fi
rustup --version

base=6503980d324f6b44bf372da0d1204920bfbf6f97
backtrace=b65ab935fb2e0d59dba8966ffca09c9cc5a5f57c
checkout "$work/verify-rust-std" https://github.com/model-checking/verify-rust-std.git "$base"
checkout "$work/backtrace" https://github.com/rust-lang/backtrace-rs.git "$backtrace"
for case in 622 625 627; do
    git -C "$work/verify-rust-std" fetch --depth=2 https://github.com/model-checking/verify-rust-std.git \
        "refs/pull/$case/head:refs/replay/$case"
    head=$(python3 -c 'import json, sys; print(json.load(open("/replay/protocol/source.json"))["heads"][sys.argv[1]])' "$case")
    test "$(git -C "$work/verify-rust-std" rev-parse "refs/replay/$case")" = "$head"
    test "$(git -C "$work/verify-rust-std" merge-base "$base" "$head")" = "$base"
    git -C "$work/verify-rust-std" diff "$base" "$head" | cmp - "/replay/patches/$case-actual.patch"
done
git -C "$work/verify-rust-std" archive --format=tar.gz -o /tmp/assurance-std-base.tar.gz "$base"
git -C "$work/backtrace" archive --format=tar.gz -o /tmp/assurance-backtrace.tar.gz "$backtrace"
checkout "$work/kani" https://github.com/model-checking/kani.git 152c6a8c875d9886a67e229247b4826d6105ccfd
git -C "$work/kani" submodule update --init --depth 1 charon
test "$(git -C "$work/kani/charon" rev-parse HEAD)" = 30cab88265206f4fa849736e704983e39a404d96

cd "$work/rust-dist-replay"
fetch https://static.rust-lang.org/dist/2026-02-05/channel-rust-nightly.toml \
    channel.toml be10e511e6ee820b1bbe6a3ad0f1e8eb5b1a50519ab13422392e3e851830bec6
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
while read -r hash url; do
    archive="${url##*/}"
    fetch "$url" "$archive" "$hash"
    tar -xf "$archive"
done < components.tsv
bash /replay/protocol/stage-linux.sh --stage-only

checkout "$work/kissat-4.0.1" https://github.com/arminbiere/kissat.git 43f02cf3e992cb44653b35e5cb26f93281552ae0
cd "$work/kissat-4.0.1"
./configure --safe
make -j 4 kissat
install build/kissat /usr/local/bin/kissat
kissat --version
dpkg-query -W -f='${Package}\t${Version}\n'
