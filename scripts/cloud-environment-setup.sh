#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 BayanDocs contributors
# SPDX-License-Identifier: MIT-0
#
# BayanDocs cloud environment setup script, version 2026-11-20.1.
#
# Installs the tools that BayanDocs agent sessions need in a Claude Code cloud environment (Ubuntu 24.04, x86-64, run as root before Claude Code starts). Paste this whole file into the environment's settings: the cloud environment menu in the session's title bar, then Edit, then "Setup script". The result is cached for about seven days, or until this script or the network settings change. Canonical copy: https://github.com/BayanDocs/docs/blob/main/scripts/cloud-environment-setup.sh
#
# Supply-chain rules (ADR-0017): every version below is pinned exactly and was at least 24 hours old when it was pinned, and every download is verified: release archives against the SHA-256 hashes in this file, pnpm's native binary against the SHA-512 hash in this file, Python packages with `pip --require-hashes`, Qt by aqtinstall against hashes from download.qt.io, Rust toolchains by rustup against the hashes in the official release manifests, and Ubuntu packages by apt from the signed archive frozen at a snapshot date. Pins change only in the monthly dependency session (docs/plan/06-agent-workflow.md), which then asks the owner to paste the new version here.
#
# Network: everything comes from the default "Trusted" list except Qt, which needs download.qt.io and master.qt.io, and grype's vulnerability database, which grype downloads from grype.anchore.io when it scans.
# The script never blocks a session: a failed step is reported, and the script still exits 0. Run `bayandocs-tools` in a session to see what was installed; full logs are in /var/log/bayandocs-setup/.

# The steps below are called indirectly through start(), which ShellCheck cannot follow.
# shellcheck disable=SC2317
set -uo pipefail
umask 022
export HOME="${HOME:-/root}" DEBIAN_FRONTEND=noninteractive PIP_DISABLE_PIP_VERSION_CHECK=1
export PATH="/root/.cargo/bin:/usr/local/go/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
# The cloud network inspects TLS with a certificate authority that is in the system trust store. pip, Python's requests library and Node.js bring their own lists of authorities, so point them at the system store (curl, apt, rustup and Go use it).
SYSTEM_CA=/etc/ssl/certs/ca-certificates.crt
export PIP_CERT="${PIP_CERT:-$SYSTEM_CA}" REQUESTS_CA_BUNDLE="${REQUESTS_CA_BUNDLE:-$SYSTEM_CA}"
export NODE_EXTRA_CA_CERTS="${NODE_EXTRA_CA_CERTS:-$SYSTEM_CA}"

# ---------------------------------------------------------------------------------------------------------------------
# Pins. Update only in the monthly dependency session, checking each publish date (at least 24 hours old) and hash.
# ---------------------------------------------------------------------------------------------------------------------
SCRIPT_VERSION=2026-11-20.1
APT_SNAPSHOT=20261223T000000Z    # Ubuntu archive as of 2026-12-23 00:00 UTC (snapshot.ubuntu.com); keep equal to the snapshot of bayan-desktop's deps/ubuntu-packages.lock
APT_PACKAGES="libgl-dev libegl-dev libvulkan-dev libxkbcommon-dev libfontconfig-dev libdbus-1-dev shellcheck"
RUST_STABLE=1.100.1              # released 2026-11-27; keep equal to rust-toolchain.toml in bayan-core and bayan-server
RUST_NIGHTLY=nightly-2026-12-23  # for fuzzing with cargo-fuzz and, with the components that bayan-core's scripts/dev-setup.sh adds, for Miri; keep equal to FUZZ_TOOLCHAIN and MIRI_TOOLCHAIN in bayan-core
NODE_VERSION=24.24.0             # LTS security release, dated 2026-12-07 in nodejs.org's index and published 2026-12-09 (high-severity fixes in HTTP/2, TLS and crypto); keep equal to bayan-core, bayan-server and bayan-web
# SHA-256 of node-v24.24.0-linux-x64.tar.xz, from nodejs.org's SHASUMS256.txt for v24.24.0, whose signature by a Node.js release key was checked
NODE_SHA256=e18f625c59096773a08eabc889e41a9b44a265478ca3ad36441b66f8216dde17
PNPM_VERSION=12.30.1             # released 2026-12-17; keep equal to bayan-web's packageManager; inside a repository, pnpm switches itself to that repository's pinned version
# SHA-512 of pnpm's native Linux binary package, @pnpm/exe.linux-x64 12.30.1 (the npm registry's integrity sha512-WMPwIwsKex7d1yHcJt+cbaDV3cgqG26kVf3+0D4lk0UbjdPwi2OpTh2lj7XaeC9yLvcY4ymwwDaK6P+TLrP5aQ==, in hex)
PNPM_SHA512=58c3f0230b0a7b1eddd721dc26df9c6da0d5ddc82a1b6ea455fdfed03e2593451b8dd3f08b63a94e1da58fb5da782f722ef718e329b0c0368ae8ff932eb3f969
QT_VERSION=6.12.1                # released 2026-11-24; keep equal to bayan-desktop's deps/qt.json; LGPL modules only (ADR-0013)
QT_ARCHIVES="qtbase qtdeclarative qtsvg qttranslations icu"

# Release binaries: name, version, URL, SHA-256, path of the binary inside the archive, and the source to build from if the download is refused. Dates are publish dates; "published hash" means the hash matches the checksum file of the release.
BINARIES=(
  # 2026-12-03, published hash; keep equal to bayan-core's .github/workflows/verify.yml and bayan-server's scripts/dev-setup.sh
  "cargo-deny 0.22.3 https://github.com/EmbarkStudios/cargo-deny/releases/download/0.22.3/cargo-deny-0.22.3-x86_64-unknown-linux-musl.tar.gz f035cdae94653ba549241b4ef9e442b35649e9f7f5c1ee462381571763a9ff8c cargo-deny-0.22.3-x86_64-unknown-linux-musl/cargo-deny crate:cargo-deny"
  # 2026-07-06 (the release publishes no checksum file)
  "mdbook 0.5.4 https://github.com/rust-lang/mdBook/releases/download/v0.5.4/mdbook-v0.5.4-x86_64-unknown-linux-musl.tar.gz 5222beabd3e37dc5be0d18ff99b79058469354db5c220153a1b92db5ba12be89 mdbook crate:mdbook"
  # 2026-05-01, published hash
  "lychee 0.24.2 https://github.com/lycheeverse/lychee/releases/download/lychee-v0.24.2/lychee-x86_64-unknown-linux-musl.tar.gz 73657a111819a30c47c08352896796f23d64e4eb2b3ed39b6d32149241566fc5 lychee-x86_64-unknown-linux-musl/lychee crate:lychee"
  # 2026-06-09 (the release publishes no checksum file)
  "cargo-fuzz 0.13.2 https://github.com/rust-fuzz/cargo-fuzz/releases/download/0.13.2/cargo-fuzz-0.13.2-x86_64-unknown-linux-musl.tar.gz b5b704018b63e0f151c17a057ac53b5111e1db545d1b9f72fee79f08a545931c cargo-fuzz crate:cargo-fuzz"
  # 2026-10-25, published hash
  "pinact 5.0.2 https://github.com/suzuki-shunsuke/pinact/releases/download/v5.0.2/pinact_linux_amd64.tar.gz 7f003d8f51e984c2264d2009d430e3e0e87ae404a0e2dc2a9a277b0f731bf5b7 pinact go:github.com/suzuki-shunsuke/pinact/v5/cmd/pinact"
  # 2026-12-17, published hash; keep equal to bayan-server's scripts/dev-setup.sh
  "grype 0.124.0 https://github.com/anchore/grype/releases/download/v0.124.0/grype_0.124.0_linux_amd64.tar.gz eac3d7bfde660dcf286c32da3e470e1dd957fe5fe31bf4b32967587b35fb28fe grype go:github.com/anchore/grype/cmd/grype"
  # 2026-10-30, published hash; keep equal to the wasm-bindgen crate in bayan-core's Cargo.lock and bayan-server's spikes/mls/Cargo.lock
  "wasm-bindgen 0.2.130 https://github.com/wasm-bindgen/wasm-bindgen/releases/download/0.2.130/wasm-bindgen-0.2.130-x86_64-unknown-linux-musl.tar.gz 9687f3bb551b9f66f37ed32a40d7913a00f7962db653054e56857bc306c3227f wasm-bindgen-0.2.130-x86_64-unknown-linux-musl/wasm-bindgen crate:wasm-bindgen-cli"
)

# Python tools, one virtual environment each. Generated with scripts/python-tool-hashes.py: req_reuse and req_zizmor in the monthly dependency round of December 2026 with the round's cutoff (2026-12-23T06:00:00Z), req_typos in the same round with the cutoff of its second docs session (2026-12-23T14:22:39Z), and req_aqtinstall in the docs part of the joint dependency round of November 2026 (cutoff 2026-11-17T00:33:43Z). Only wheels that CPython 3.11-3.14 can install on Ubuntu 24.04 are listed, and every tool is installed from wheels only (REUSE publishes one since version 6.3.0).
req_reuse() { cat <<'EOF'
attrs==26.1.0 \
    --hash=sha256:c647aa4a12dfbad9333ca4e71fe62ddc36f4e63b2d260a37a8b83d2f043ac309
boolean-py==5.0 \
    --hash=sha256:ef28a70bd43115208441b53a045d1549e2f0ec6e3d08a9d142cbc41c1938e8d9
click==8.5.1 \
    --hash=sha256:8bb5376d2006950386f8c6427613334a2acadc5f559cb80e638d00b4df957e37
jinja2==3.1.6 \
    --hash=sha256:85ece4451f492d0c13c5dd7c13a64681a86afae63a5f347908daf103ce6d2f67
license-expression==30.4.4 \
    --hash=sha256:421788fdcadb41f049d2dc934ce666626265aeccefddd25e162a26f23bcbf8a4
markupsafe==3.0.4 \
    --hash=sha256:434139499bb20b502ed3baa1f169e618f924a97e7a777fea1a49446d80106cf6 \
    --hash=sha256:6da83a088f8ef93b2d483a8232a4dbf4d69d3d8496b568a03c56becac43e1808 \
    --hash=sha256:8e124f974786f831d6043728e38296969d3579db8896fe004682f5758e613581 \
    --hash=sha256:a8e9f292fcda89b324f2f5c91d13f1424a153e40fc2756f38ee23b15835ff300 \
    --hash=sha256:b4a635a0487774f841cb1fb62e907e7195cc95bc761e053184b8acc3ceb20733
python-debian==1.1.1 \
    --hash=sha256:f98ae013e8e5310e49041cc3860a7105df73af73d4ff1d8afb474770d328a6ad
python-magic==0.4.27 \
    --hash=sha256:c212960ad306f700aa0d01e5d7a325d20548ff97eb9920dcd29513174f0294d3
reuse==6.3.0 \
    --hash=sha256:be6b598aa6d5cdf44af0da265572a72f0adcd30033857af874fd8607188259c1
tomlkit==0.15.3 \
    --hash=sha256:a83ce6de3b648e68dd9b50aabadad749ba823eb58b1d026f3c0a283c4767a9c1
EOF
}
req_zizmor() { cat <<'EOF'
zizmor==1.33.1 \
    --hash=sha256:49eb92a95347e7da58c3123e4d5b297dbb6fe8ecc328e9db68df14c08e25e151
EOF
}
req_typos() { cat <<'EOF'
typos==1.53.0 \
    --hash=sha256:c4bb011a3f73e7dcea6d5a8e753e5922219ac965df8a92973689c7c5644dcd74
EOF
}
req_aqtinstall() { cat <<'EOF'
aqtinstall==3.3.0 \
    --hash=sha256:e88dbd87226f276fdd5d05347a44578d390d93a7f176e9476fbda0a7c9635f69
backports-zstd==1.8.0 ; python_full_version < '3.14' \
    --hash=sha256:44a9004f9e809ea56910d326d21946650369db59eb86edc0c76840f21530704c \
    --hash=sha256:9c7fe40a58dbe1fd358e0ceb5b6b3f50a9b328f8fff42dcb3bdaeb9a022c2506 \
    --hash=sha256:f9e9aa28a44db1897fb637f037175566f3b75890d4bae6cae7ba34f1df1e0804
beautifulsoup4==4.15.0 \
    --hash=sha256:d6f88de62e1d4e38ecb1077eb9724cd0eff29d2a08ca16a401e9b9e93f117cf9
brotli==1.2.1 ; platform_python_implementation == 'CPython' \
    --hash=sha256:264fd5b200f6f6170cb551a4b9fcaabf8aa846ddaefe72db4d5f49f9d3743df9 \
    --hash=sha256:4b9dd0173ca5e01d1eb307d3c184fe8c09bdc168ede560889b1018d216d38c61 \
    --hash=sha256:6b3c3d5794212a54434b4856f808f7bdf7ad48eacadaadb5b2346fc9a639365a \
    --hash=sha256:a998857af4fcd19920bdf5f30f0f1a23f38472a703d33e49168cd4fd32438377
bs4==0.0.2 \
    --hash=sha256:abf8742c0805ef7f662dce4b51cca104cffe52b835238afc169142ab9b3fbccc
certifi==2026.10.23 \
    --hash=sha256:e9b54de76e530bb6cf0ccd036787103acb58fd42ba930ea8bf948ddbaa2f61d1
charset-normalizer==3.5.2 \
    --hash=sha256:1c50fe28bbc2ced33386f298650d91218076c05420e6cbd790b913adc41659e7 \
    --hash=sha256:211d5a3eb6af8f513b8d4ca19a8c1b7accab1b5f0d3175f9826b03c1a920dc1f \
    --hash=sha256:34276fd796040bf0993ab33a369aa572e6979c7aab225a88893667ad8eac8f7a \
    --hash=sha256:3d31298449090ab8d47b7b1b2a555ff73cac7ed438a08b7ac160980c7ebed649 \
    --hash=sha256:6bd128f206a7752ae1f2ab6c61bf8a24ba28913a10df8b14c2637b973ff97a80 \
    --hash=sha256:7218e8f32b0956cfcd048fd42d9d5779809745ca1d86113ca56f66e7ae1549c4 \
    --hash=sha256:b6b751274acb69d77b3323d6b7dbaa3c7fdfc1eb829b7eb61d262f32e1af9685
defusedxml==0.7.1 \
    --hash=sha256:a352e7e428770286cc899e2542b6cdaedb2b4953ff269a210103ec58f6198a61
humanize==4.17.0 \
    --hash=sha256:02d0899527760efe18011944f882df4970943b4cdff7b5a0ba7fed43a576ef98
idna==3.20 \
    --hash=sha256:ab7ae7122974553370f0bdb919e1a960b2cd1bc1ef0276416d896db81c14582c
inflate64==1.0.4 \
    --hash=sha256:61f51f80fa6f367288343c1a2cd20a42af454883087064e9274fd2a8c3a5a200 \
    --hash=sha256:62d1aac3aba094ae42e27ce7581b414c90f218248be0953b6aeb11a127225e5d \
    --hash=sha256:6f0993214dea0738c557fa56c13cd9083aef0097a201d726c21984ad7f577514 \
    --hash=sha256:ec40c0383cbd84d845dcb785a48ae76eef43246c923f84fda380fdd5ea653d3c \
    --hash=sha256:f62a13d0327631778fa2a47c308ae2b07b2659b7bb8564783259ac65949f8c0c
multivolumefile==0.2.3 \
    --hash=sha256:237f4353b60af1703087cf7725755a1f6fcaeeea48421e1896940cd1c920d678
patch-ng==1.19.1 \
    --hash=sha256:d45fd47b3f74b48c3e336690341876bb26244a077a06f5f7e6e47c19c15c1ca4
psutil==7.2.2 ; sys_platform != 'cygwin' \
    --hash=sha256:076a2d2f923fd4821644f5ba89f059523da90dc9014e85f8e45a5774ca5bc6f9 \
    --hash=sha256:1a571f2330c966c62aeda00dd24620425d4b0cc86881c89861fbc04549e5dc63 \
    --hash=sha256:1fa4ecf83bcdf6e6c8f4449aff98eefb5d0604bf88cb883d7da3d8d2d909546a
py7zr==1.1.4 \
    --hash=sha256:f6f868a457a6bd485b78d26e619045718bcd0b7720a6bf97d5fe86a1523423e8
pybcj==1.0.8 \
    --hash=sha256:0de1f6c90178f5947e4b578821aa2f1f87a78a761ae603aa33a8ad3d8b9b9cac \
    --hash=sha256:3817997e73d60ccbc731a47e007fe02213eee816cfe6070eb8347c6286aa3cc2 \
    --hash=sha256:a50b58f9b9d9978c55e3219b6816a1021a778b028a810b36aa754407591cb5ae \
    --hash=sha256:e5e67ec32176985bbf941185319a3fe385527b6826d457a8ec67dd43b5f0b5fa \
    --hash=sha256:f23a36e978f4620db473b08239ab56dc57a479c83fd5d3808bc95e5bdbc1a703
pycryptodomex==3.24.2 \
    --hash=sha256:1f63e86c2e9e81aaaf3d4dbd9342058f8b7269dce18d9671817a7cb6d1a764b1 \
    --hash=sha256:e340408a601003f235b50117cd16f87b2a5b4760765aafe93340eeaadeb0414d \
    --hash=sha256:fca1303bc8e9ad6a2e61e8e528161f1988776d12b7f523ec2b02e0e2e991424a
pyppmd==1.3.1 \
    --hash=sha256:1bd6d179ad39b6191ca0cbe62fb9592f33f49277b4384ad7bc5eb0e6ca27ebee \
    --hash=sha256:385e92c97c42e8a6f0bfc0e4acfc6c074cb1ba3a2f650f292696dd9f19e2e603 \
    --hash=sha256:89730cf026416ae2546c92738966ecf117c8176d52c229ad621a61c34643818b \
    --hash=sha256:bd00522ddfcc292304577386b6c217758c0c10e1fb9ce7877ad7d3b7b821a808 \
    --hash=sha256:d1683e6d1ba09e377e0ae02de3a518191a3d63ccdb0b6037c74e6ddf577b5644
requests==2.34.2 \
    --hash=sha256:2a0d60c172f83ac6ab31e4554906c0f3b3588d37b5cb939b1c061f4907e278e0
semantic-version==2.10.0 \
    --hash=sha256:de78a3b8e0feda74cabc54aab2da702113e33ac9d9eb9d2389bcf1f58b7d9177
soupsieve==2.10 ; python_full_version < '3.11.5' \
    --hash=sha256:8596eb8967d744174820280fa62b4542a2e955bfaccca73ed8a13c6eb8e9b502
soupsieve==4.1.1 ; python_full_version >= '3.11.5' \
    --hash=sha256:8ff3422dab0b720fb667ee79864d80531a0e57994a13eb701697719ffcb751f6
texttable==1.7.3 \
    --hash=sha256:b8eaebd6d32565ce85b79b17e2aa52815889249b37bb6dd0894d3eca67c329f8
typing-extensions==4.16.0 \
    --hash=sha256:481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8
urllib3==2.8.0 \
    --hash=sha256:0cf3cae568d36aa9576b28dfb35f11328f1cb974ca7647d9475ebb86c75ac6e3
EOF
}

# ---------------------------------------------------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------------------------------------------------
TOOLS=/opt/bayandocs
LOG_DIR=/var/log/bayandocs-setup
mkdir -p "$TOOLS" "$LOG_DIR"
: >"$LOG_DIR/status.txt"
declare -A JOBS=()

note() { printf '%-7s %-12s %s\n' "$1" "$2" "${3:-}" >>"$LOG_DIR/status.txt"; }

# Run a step in the background with `set -e`, logging to its own file.
start() {
  local name=$1
  shift
  (set -e; "$@") >>"$LOG_DIR/$name.log" 2>&1 &
  JOBS[$name]=$!
}

# Wait for a step; record a failure if it did not succeed.
finish() {
  local name=$1 rc=0
  wait "${JOBS[$name]}" || rc=$?
  unset "JOBS[$name]"
  [ "$rc" -eq 0 ] || note FAILED "$name" "exit code $rc; see $LOG_DIR/$name.log"
  return "$rc"
}

# Download over HTTPS and verify the SHA-256 hash. Returns 2 if the download fails and 3 if the hash does not match.
fetch() {
  local url=$1 sha=$2 out=$3
  curl --proto '=https' --tlsv1.2 --fail --silent --show-error --location --retry 3 --retry-delay 2 \
    --connect-timeout 20 --max-time 300 --output "$out" "$url" || return 2
  echo "$sha  $out" | sha256sum --check --status || { echo "SHA-256 mismatch for $url" >&2; return 3; }
}

# The same, for downloads whose publisher states a SHA-512 hash (npm packages). Returns 2 if the download fails and 3 if the hash does not match.
fetch_sha512() {
  local url=$1 sha=$2 out=$3
  curl --proto '=https' --tlsv1.2 --fail --silent --show-error --location --retry 3 --retry-delay 2 \
    --connect-timeout 20 --max-time 300 --output "$out" "$url" || return 2
  echo "$sha  $out" | sha512sum --check --status || { echo "SHA-512 mismatch for $url" >&2; return 3; }
}

# ---------------------------------------------------------------------------------------------------------------------
# Steps
# ---------------------------------------------------------------------------------------------------------------------
step_apt() {
  # Development headers that Qt 6 needs to build and run headless, plus ShellCheck for scripts.
  local package status missing=""
  for package in $APT_PACKAGES; do
    # Not "dpkg-query … | grep -q": grep -q stops reading at the first match, and under pipefail the pipeline could then fail and report an installed package as missing.
    status=$(dpkg-query -W -f='${Status}' "$package" 2>/dev/null) || status=""
    case $status in
      *"install ok installed"*) ;;
      *) missing="$missing $package" ;;
    esac
  done
  if [ -n "$missing" ]; then
    timeout 200 apt-get -o DPkg::Lock::Timeout=60 -o Acquire::Retries=3 update --snapshot "$APT_SNAPSHOT"
    # shellcheck disable=SC2086
    timeout 200 apt-get -o DPkg::Lock::Timeout=60 install -y --no-install-recommends --snapshot "$APT_SNAPSHOT" $APT_PACKAGES
    apt-get clean
  fi
  note ok apt "Qt build headers and shellcheck (Ubuntu snapshot $APT_SNAPSHOT)"
}

step_rust() {
  command -v rustup >/dev/null || { echo "rustup is not installed in this image" >&2; return 1; }
  rustup set auto-self-update disable
  timeout 240 rustup toolchain install "$RUST_STABLE" --profile minimal --component clippy,rustfmt \
    --target wasm32-unknown-unknown --no-self-update
  rustup default "$RUST_STABLE"
  note ok rust "$RUST_STABLE (default) with clippy, rustfmt, wasm32-unknown-unknown"
  timeout 240 rustup toolchain install "$RUST_NIGHTLY" --profile minimal --no-self-update
  note ok rust-nightly "$RUST_NIGHTLY (for fuzzing; bayan-core's scripts/dev-setup.sh adds Miri to it)"
  # Cargo enforces the 24-hour minimum age natively from Rust 1.100 (ADR-0017); older versions only warn about the setting.
  local minor config="${CARGO_HOME:-$HOME/.cargo}/config.toml"
  minor=$(cut -d. -f2 <<<"$RUST_STABLE")
  if [ "$minor" -ge 100 ] && ! grep -qs 'global-min-publish-age' "$config"; then
    printf '\n[registry]\nglobal-min-publish-age = "1 day"\n' >>"$config"
  fi
}

# Install one release binary; if the download is refused, leave a note so that it is built from source later.
install_binary() {
  local name=$1 version=$2 url=$3 sha=$4 member=$5 source=$6 dir="$TOOLS/$1-$2" tmp rc=0
  if [ ! -x "$dir/$name" ]; then
    tmp=$(mktemp -d)
    fetch "$url" "$sha" "$tmp/archive.tar.gz" || rc=$?
    if [ "$rc" -eq 2 ]; then
      echo "$name $version $source" >"$LOG_DIR/pending-$name"
      note later "$name" "download refused; building $version from source"
      rm -rf -- "$tmp"
      return 0
    fi
    [ "$rc" -eq 0 ] || { rm -rf -- "$tmp"; return "$rc"; }
    tar -xzf "$tmp/archive.tar.gz" -C "$tmp" --no-same-owner "$member"
    install -D -m 0755 "$tmp/$member" "$dir/$name"
    rm -rf -- "$tmp"
  fi
  ln -sfn "$dir/$name" "/usr/local/bin/$name"
  note ok "$name" "$version"
}

# Fallback: build a tool from source when its release download was refused. Cargo checks every crate against Cargo.lock (`--locked`), and Go checks every module against the checksum database, so integrity still holds.
build_from_source() {
  local name=$1 version=$2 source=$3 dir="$TOOLS/$1-$2"
  case "$source" in
    crate:*)
      timeout 280 cargo "+$RUST_STABLE" install --locked --quiet --root "$dir.build" --version "$version" "${source#crate:}"
      install -D -m 0755 "$dir.build/bin/$name" "$dir/$name"
      rm -rf -- "$dir.build"
      ;;
    go:*)
      GOBIN="$dir" GOFLAGS=-trimpath timeout 280 go install "${source#go:}@v$version"
      ;;
  esac
  ln -sfn "$dir/$name" "/usr/local/bin/$name"
  rm -f -- "$LOG_DIR/pending-$name"
  note ok "$name" "$version (built from source)"
}

step_node() {
  local dir="/opt/node-v$NODE_VERSION-linux-x64" pnpm_dir="/opt/pnpm-$PNPM_VERSION" tmp
  if [ "$("$dir/bin/node" --version 2>/dev/null)" != "v$NODE_VERSION" ]; then
    tmp=$(mktemp -d)
    fetch "https://nodejs.org/dist/v$NODE_VERSION/node-v$NODE_VERSION-linux-x64.tar.xz" "$NODE_SHA256" "$tmp/node.tar.xz"
    tar -xJf "$tmp/node.tar.xz" -C /opt --no-same-owner
    rm -rf -- "$tmp"
  fi
  ln -sfn "$dir" "$TOOLS/node"
  # pnpm's native binary, from its npm package @pnpm/exe.linux-x64, checked against the SHA-512 pinned above. Corepack is not used: Node.js 25 and later no longer ship it, and it checked only pnpm's small JavaScript wrapper, not the native binary that does the work. Inside each repository, this pnpm switches itself to the version pinned in the repository's packageManager field, verified against the repository's lockfile and npm's signature.
  if [ "$(cat "$pnpm_dir/.bayandocs-sha512" 2>/dev/null)" != "$PNPM_SHA512" ] || [ ! -x "$pnpm_dir/pnpm" ]; then
    tmp=$(mktemp -d)
    fetch_sha512 "https://registry.npmjs.org/@pnpm/exe.linux-x64/-/exe.linux-x64-$PNPM_VERSION.tgz" "$PNPM_SHA512" "$tmp/pnpm.tgz"
    tar -xzf "$tmp/pnpm.tgz" -C "$tmp" package/pnpm
    rm -rf -- "$pnpm_dir"
    mkdir -p "$pnpm_dir"
    install -m 0755 "$tmp/package/pnpm" "$pnpm_dir/pnpm"
    echo "$PNPM_SHA512" >"$pnpm_dir/.bayandocs-sha512"
    rm -rf -- "$tmp"
  fi
  ln -sfn "$pnpm_dir" "$TOOLS/pnpm"
  # Passive fence: never run dependency install scripts (pnpm also blocks dependency builds by default).
  grep -qsx 'ignore-scripts=true' "$HOME/.npmrc" || echo 'ignore-scripts=true' >>"$HOME/.npmrc"
  note ok node "$NODE_VERSION (default node); pnpm $PNPM_VERSION native binary, SHA-512 checked (switches to each repository's pinned pnpm)"
}

# Create a virtual environment for one Python tool from hash-pinned requirements and link its commands. The environment's directory name includes a hash of the requirements, so changing a pin always produces a fresh environment.
install_python_tool() {
  local name=$1 commands=$2 requirements=$3 version digest venv command
  version=$("$requirements" | sed -n "s/^$name==\([^ ]*\).*/\1/p")
  digest=$("$requirements" | sha256sum | cut -c1-12)
  venv="$TOOLS/python/$name-$version-$digest"
  if [ ! -x "$venv/bin/${commands%% *}" ]; then
    rm -rf -- "$venv"
    python3 -m venv "$venv"
    local pip=("$venv/bin/pip" install --no-input --no-cache-dir --timeout 60 --retries 3 --require-hashes)
    "$requirements" >"$venv/requirements.txt"
    timeout 200 "${pip[@]}" --only-binary :all: -r "$venv/requirements.txt"
  fi
  for command in $commands; do ln -sfn "$venv/bin/$command" "/usr/local/bin/$command"; done
  note ok "$name" "$version"
}

step_qt() {
  local prefix="/opt/Qt/$QT_VERSION/gcc_64"
  if [ "$(cat "$prefix/.bayandocs-archives" 2>/dev/null)" != "$QT_ARCHIVES" ]; then
    # Archives come from Qt's own master server; aqtinstall checks each one against its hash on download.qt.io.
    mkdir -p /opt/Qt && cd /opt/Qt # aqtinstall writes aqtinstall.log into the current directory
    # shellcheck disable=SC2086
    timeout 240 /usr/local/bin/aqt install-qt linux desktop "$QT_VERSION" linux_gcc_64 \
      --base https://master.qt.io --outputdir /opt/Qt --archives $QT_ARCHIVES
    echo "$QT_ARCHIVES" >"$prefix/.bayandocs-archives"
  fi
  note ok qt "$QT_VERSION in $prefix ($QT_ARCHIVES)"
}

write_profile() {
  cat >/etc/profile.d/zz-bayandocs.sh <<EOF
# Written by the BayanDocs cloud environment setup script ($SCRIPT_VERSION).
case ":\$PATH:" in *":\$HOME/.cargo/bin:"*) ;; *) export PATH="\$HOME/.cargo/bin:\$PATH" ;; esac
export PATH="$TOOLS/pnpm:$TOOLS/node/bin:\$PATH"
export QT_ROOT_DIR="/opt/Qt/$QT_VERSION/gcc_64"
export CMAKE_PREFIX_PATH="/opt/Qt/$QT_VERSION/gcc_64\${CMAKE_PREFIX_PATH:+:\$CMAKE_PREFIX_PATH}"
export QT_QPA_PLATFORM=offscreen
# grype never looks for newer versions of itself: pins change only in the monthly dependency session.
export GRYPE_CHECK_FOR_APP_UPDATE=false
case "\${LANG:-C}" in C|POSIX) export LANG=C.UTF-8 ;; esac
EOF
  cat >/usr/local/bin/bayandocs-tools <<'EOF'
#!/bin/sh
# Shows what the BayanDocs cloud environment setup script installed (logs: /var/log/bayandocs-setup/).
cat /var/log/bayandocs-setup/summary.txt 2>/dev/null || echo "The BayanDocs setup script has not run in this environment."
EOF
  chmod 0755 /usr/local/bin/bayandocs-tools
}

# ---------------------------------------------------------------------------------------------------------------------
# Main: independent steps run in parallel to stay well inside the five-minute caching limit.
# ---------------------------------------------------------------------------------------------------------------------
started=$(date +%s)
# Whatever happens, never fail the session start.
trap 'rc=$?; [ "$rc" -eq 0 ] || echo "BayanDocs setup stopped early (exit code $rc); see $LOG_DIR" | tee -a "$LOG_DIR/summary.txt"; exit 0' EXIT
echo "BayanDocs setup $SCRIPT_VERSION: installing tools (logs in $LOG_DIR)"
rm -f -- "$LOG_DIR"/pending-*

start apt step_apt
start rust step_rust
start node step_node
for spec in "${BINARIES[@]}"; do
  read -r name _ <<<"$spec"
  # shellcheck disable=SC2086
  start "$name" install_binary $spec
done
start reuse install_python_tool reuse reuse req_reuse
start zizmor install_python_tool zizmor zizmor req_zizmor
start typos install_python_tool typos typos req_typos
start aqtinstall install_python_tool aqtinstall aqt req_aqtinstall

if finish aqtinstall; then start qt step_qt; else note FAILED qt "skipped because aqtinstall failed"; fi
for spec in "${BINARIES[@]}"; do
  read -r name _ <<<"$spec"
  finish "$name" || true
done
rust_ok=true
finish rust || rust_ok=false

# Build from source any release binary whose download was refused (needs the Rust and Go toolchains).
for pending in "$LOG_DIR"/pending-*; do
  [ -e "$pending" ] || continue
  read -r name version source <"$pending"
  if [ "${source%%:*}" = crate ] && ! $rust_ok; then
    note FAILED "$name" "not built: the Rust toolchain step failed"
    continue
  fi
  start "$name-source" build_from_source "$name" "$version" "$source"
done
for name in "${!JOBS[@]}"; do finish "$name" || true; done

# bayan-desktop pins its own CMake, Ninja, clang-format and clang-tidy (with hashes) and installs them with its scripts/dev-setup.sh, which reuses the Qt installed above. Repositories are cloned before this script runs; in sessions without bayan-desktop this does nothing.
# The tools are deliberately not linked into /usr/local/bin: the pinned CMake is version 4, which refuses projects that declare cmake_minimum_required below 3.5 (as some C and C++ code that Rust build scripts compile still does), so it must not become the cmake of every repository. Agents working on bayan-desktop load its environment file first, as that repository's AGENTS.md says.
DESKTOP_TOOLS="$HOME/.local/share/bayandocs/desktop-tools"
if [ -x /home/user/bayan-desktop/scripts/dev-setup.sh ]; then
  if BAYAN_TOOLS_DIR="$DESKTOP_TOOLS" /home/user/bayan-desktop/scripts/dev-setup.sh >"$LOG_DIR/desktop-tools.log" 2>&1; then
    note ok desktop-tools "bayan-desktop's pinned build tools (scripts/dev-setup.sh); to use them: . $DESKTOP_TOOLS/env.sh"
  else
    note FAILED desktop-tools "see $LOG_DIR/desktop-tools.log"
  fi
fi

write_profile
{
  echo "BayanDocs cloud environment, setup script $SCRIPT_VERSION, finished $(date -u +%Y-%m-%dT%H:%MZ) in $(($(date +%s) - started)) s"
  grep -v '^later' "$LOG_DIR/status.txt" | sort -k2,2
} >"$LOG_DIR/summary.txt"
cat "$LOG_DIR/summary.txt"
if [ -x /home/user/bayan-web/scripts/dev-setup.sh ]; then /home/user/bayan-web/scripts/dev-setup.sh >/var/log/bayandocs-setup/bayan-web.log 2>&1 || echo "bayan-web dev-setup failed; see /var/log/bayandocs-setup/bayan-web.log"; fi
exit 0
