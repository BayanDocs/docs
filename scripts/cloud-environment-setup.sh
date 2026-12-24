#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 BayanDocs contributors
# SPDX-License-Identifier: MIT-0
#
# BayanDocs cloud environment setup script, version 2026-12-24.1.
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
SCRIPT_VERSION=2026-12-24.1
APT_SNAPSHOT=20261223T000000Z    # Ubuntu archive as of 2026-12-23 00:00 UTC (snapshot.ubuntu.com): before the cutoff, on or after the newest Ubuntu package of this environment's image (which the image no longer logs, so the monthly session proves the date with dry runs), and within those bounds the snapshot date of the CI locks (deps/ubuntu-packages.lock in bayan-desktop and bayan-web); docs/developer/dependency-update-runbook.md, "Agent environment"
APT_PACKAGES="libgl-dev libegl-dev libvulkan-dev libxkbcommon-dev libfontconfig-dev libdbus-1-dev shellcheck"
RUST_STABLE=1.100.1              # released 2026-11-27; keep equal to rust-toolchain.toml in bayan-core and bayan-server
RUST_NIGHTLY=nightly-2026-12-23  # for fuzzing with cargo-fuzz and for Miri; keep equal to FUZZ_TOOLCHAIN and MIRI_TOOLCHAIN in bayan-core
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

# Python tools, one virtual environment each. Generated with scripts/python-tool-hashes.py in the monthly dependency round of December 2026: req_reuse and req_zizmor with the round's cutoff (2026-12-23T06:00:00Z), because the five repositories' REUSE and workflow-lint workflows pin the same versions, and req_typos and req_aqtinstall, which only this repository pins, with the cutoff of the round's second docs session (2026-12-23T14:22:39Z). Only wheels that CPython 3.11-3.14 can install on Ubuntu 24.04 are listed, and every tool is installed from wheels only (REUSE publishes one since version 6.3.0).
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
backports-zstd==1.9.0 ; python_full_version < '3.14' \
    --hash=sha256:30d3589e6aeee6253a06333efc5452b8eef96e8f2deca6c6fea532bcf01eed32 \
    --hash=sha256:5a557737da63ece172a0d7265fda2818d2dfdb4f4764cf4ec996c6657f42da20 \
    --hash=sha256:fe96329225c7957a3f7c552c8fe75c9478dd1cf48cb45572db43087b31a94c0b
beautifulsoup4==4.15.0 \
    --hash=sha256:d6f88de62e1d4e38ecb1077eb9724cd0eff29d2a08ca16a401e9b9e93f117cf9
brotli==1.2.1 ; platform_python_implementation == 'CPython' \
    --hash=sha256:264fd5b200f6f6170cb551a4b9fcaabf8aa846ddaefe72db4d5f49f9d3743df9 \
    --hash=sha256:4b9dd0173ca5e01d1eb307d3c184fe8c09bdc168ede560889b1018d216d38c61 \
    --hash=sha256:6b3c3d5794212a54434b4856f808f7bdf7ad48eacadaadb5b2346fc9a639365a \
    --hash=sha256:a998857af4fcd19920bdf5f30f0f1a23f38472a703d33e49168cd4fd32438377
bs4==0.0.2 \
    --hash=sha256:abf8742c0805ef7f662dce4b51cca104cffe52b835238afc169142ab9b3fbccc
certifi==2026.11.20 \
    --hash=sha256:7422df25243767b9877031a2248cb14d09ddac9beee846f4cef3d5c9191d488f
charset-normalizer==3.5.3 \
    --hash=sha256:26c6ad87bb79628954b52f8f7b9e18ab5cd9667546712ded9689fb7677e630d6 \
    --hash=sha256:2a6f937e0b70133d1f826d0a253331b6fe1a4c874808cc12e16f2fb8177042f4 \
    --hash=sha256:656b9744bac4493561d28b56d7d646afd7a8471254ef7004d849aa8368020037 \
    --hash=sha256:7a7e5bb8974842ad747d4a2b9fb928f84c3cdbe2c2fd7e405197fc1a1badaeaa \
    --hash=sha256:96e268b0cbda016ac519513294fcd17032264085b600abaac58b93049477e132 \
    --hash=sha256:e5e4785d8a0adeadfbdf75f4efc357911842674651cbafd7e97f69b11ec3cbc6 \
    --hash=sha256:ee9de080e8d6221bbe4ba2667367b1cee0f47a53f60ffc5e431b698cd2f2b214
defusedxml==0.7.1 \
    --hash=sha256:a352e7e428770286cc899e2542b6cdaedb2b4953ff269a210103ec58f6198a61
humanize==4.17.0 \
    --hash=sha256:02d0899527760efe18011944f882df4970943b4cdff7b5a0ba7fed43a576ef98
idna==3.22 \
    --hash=sha256:31a31af1332d71003834bba75d6ace36b5c68932a27e803d745d3fb0e78988e4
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
pyppmd==1.3.3 \
    --hash=sha256:03b399cda832daa06bc81408fb502f55b18fdade5fd89eeca10f8961fd3ea2ee \
    --hash=sha256:1a1aeacae8796229b53dea13c429c5a51d749f9161613d1592fff93b6b305afb \
    --hash=sha256:67c6fd8087cd330dca1c510ae47ad216e02843a2a509d5158506b2716b00e525 \
    --hash=sha256:9c456dbfa59321e06be0f5724f9de133b35389bdc4b0098a114bf24fd2a9de28 \
    --hash=sha256:f9c1080fb82365eb991c96905ba89227c191fa3223903297e4e014de382cb9bb
requests==2.34.2 \
    --hash=sha256:2a0d60c172f83ac6ab31e4554906c0f3b3588d37b5cb939b1c061f4907e278e0
semantic-version==2.10.0 \
    --hash=sha256:de78a3b8e0feda74cabc54aab2da702113e33ac9d9eb9d2389bcf1f58b7d9177
soupsieve==2.10 ; python_full_version < '3.11.5' \
    --hash=sha256:8596eb8967d744174820280fa62b4542a2e955bfaccca73ed8a13c6eb8e9b502
soupsieve==4.1.6 ; python_full_version >= '3.11.5' \
    --hash=sha256:85558f511c7d71e6695637939f3ff5997d54100abeca44df0d02903fe9368808
texttable==1.7.6 \
    --hash=sha256:34ffb8aa73dc6b1f4a2fc277b3352a82c5f73b7e37e1e3b88d484c01afbd52ea
typing-extensions==4.16.0 \
    --hash=sha256:481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8
urllib3==2.8.1 \
    --hash=sha256:12e17a1ecf5a4b92c85b50e43c624b039033bf0ffadb98f77cd8e53fa57b0435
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
  local package status missing="" try rc problem again out="$LOG_DIR/apt-output.txt"
  for package in $APT_PACKAGES; do
    # Not "dpkg-query … | grep -q": grep -q stops reading at the first match, and under pipefail the pipeline could then fail and report an installed package as missing.
    status=$(dpkg-query -W -f='${Status}' "$package" 2>/dev/null) || status=""
    case $status in
      *"install ok installed"*) ;;
      *) missing="$missing $package" ;;
    esac
  done
  if [ -n "$missing" ]; then
    again="once snapshot.ubuntu.com answers, run as root: apt-get update --snapshot $APT_SNAPSHOT && apt-get install -y --no-install-recommends --snapshot $APT_SNAPSHOT$missing"
    # snapshot.ubuntu.com is sometimes down for a while (work package X-005), so a failed apt-get update is tried once more after a short pause. apt-get update only warns, and exits 0, when it cannot reach a source, so its output counts too. Two tries of at most 75 s, the pause and the install (at most 120 s) end within the five-minute limit (see Main).
    for try in 1 2; do
      rc=0
      timeout 75 apt-get -o DPkg::Lock::Timeout=60 -o Acquire::Retries=3 update --snapshot "$APT_SNAPSHOT" >"$out" 2>&1 || rc=$?
      cat "$out"
      problem=$(grep -m 1 -E '^(E: |[EW]: Failed to fetch https://snapshot\.ubuntu\.com/)' "$out") || problem=""
      case $rc in
        0) ;;
        124) problem="did not finish within 75 s" ;;
        *) problem=${problem:-"apt-get update stopped with exit code $rc"} ;;
      esac
      [ -n "$problem" ] || break
      if [ "$try" -eq 2 ]; then
        case $problem in
          "did not finish"* | *"Failed to fetch"*)
            note FAILED apt "the Ubuntu snapshot $APT_SNAPSHOT could not be reached, also not on a second try ($problem). No other problem was found: $again" ;;
          *) note FAILED apt "apt-get update --snapshot $APT_SNAPSHOT failed twice ($problem)" ;;
        esac
        return 1
      fi
      sleep 15
    done
    rc=0
    # shellcheck disable=SC2086
    timeout 120 apt-get -o DPkg::Lock::Timeout=60 install -y --no-install-recommends --snapshot "$APT_SNAPSHOT" $APT_PACKAGES >"$out" 2>&1 || rc=$?
    cat "$out"
    if [ "$rc" -ne 0 ]; then
      # The snapshot can also stop answering after the update, while the install downloads the package files from it: apt then says "E: Failed to fetch https://snapshot.ubuntu.com/…/pool/…" and "E: Unable to fetch some archives…". The install is not tried again, because the five-minute limit leaves no room for it.
      problem=$(grep -m 1 -E '^E: Failed to fetch https://snapshot\.ubuntu\.com/' "$out") || problem=""
      if [ -n "$problem" ]; then
        note FAILED apt "the Ubuntu snapshot $APT_SNAPSHOT could not be reached while apt downloaded the packages ($problem). No other problem was found: $again"
        return 1
      fi
      # A -dev package needs exactly the version of its library that was current at the snapshot date. When the image already has a newer version (a security update), apt does not downgrade it and reports "unmet dependencies", for example "libxml2-dev : Depends: libxml2 (= 2.9.14+dfsg-1.3ubuntu3.9) but 2.9.14+dfsg-1.3ubuntu3.10 is to be installed".
      problem=$(grep -m 1 -E '\(= [^)]+\) but [^ ]+ is to be installed' "$out") || problem=""
      if [ -n "$problem" ]; then
        note FAILED apt "the image has newer libraries than the Ubuntu snapshot $APT_SNAPSHOT, and apt does not downgrade them (${problem# }). APT_SNAPSHOT must move to a date on or after the image's newest package (docs/developer/dependency-update-runbook.md, \"Agent environment\"): report it, for an entry in docs issue #7. Until then, bayan-desktop's CI container installs these headers from its lock (bayan-desktop's AGENTS.md, \"Ubuntu packages\")"
      fi
      return 1
    fi
    apt-get clean
  fi
  note ok apt "Qt build headers and shellcheck (Ubuntu snapshot $APT_SNAPSHOT)"
}

step_rust() {
  command -v rustup >/dev/null || { echo "rustup is not installed in this image" >&2; return 1; }
  rustup set auto-self-update disable
  timeout 240 rustup toolchain install "$RUST_STABLE" --profile minimal --component clippy,rustfmt \
    --target wasm32-unknown-unknown,wasm32-wasip1 --no-self-update
  rustup default "$RUST_STABLE"
  note ok rust "$RUST_STABLE (default) with clippy, rustfmt, wasm32-unknown-unknown, wasm32-wasip1"
  # Cargo enforces the 24-hour minimum age natively from Rust 1.100 (ADR-0017); older versions only warn about the setting. It is set right after the stable toolchain, so that every Cargo command after it, cargo miri setup among them, runs with the minimum age, whatever happens to the nightly toolchain.
  local minor config="${CARGO_HOME:-$HOME/.cargo}/config.toml" changed
  minor=$(cut -d. -f2 <<<"$RUST_STABLE")
  if [ "$minor" -ge 100 ]; then
    # The value is exactly the project's, "1 day": a different one already in the file, weaker or stricter, is replaced, and the replacement is reported.
    if changed=$(python3 -I - "$config" <<'PY'
import json, pathlib, re, sys, tomllib
path = pathlib.Path(sys.argv[1])
want = "1 day"
text = path.read_text(encoding="utf-8") if path.exists() else ""
registry = tomllib.loads(text).get("registry")  # a file that is not valid TOML stops here, unchanged
old = None if registry is None else registry.get("global-min-publish-age")
if old == want:
    sys.exit(0)
key = f'global-min-publish-age = "{want}"\n'
lines = text.splitlines(keepends=True)
header = next((i for i, line in enumerate(lines) if line.split("#", 1)[0].strip() == "[registry]"), None)
if registry is None:
    text += ("\n" if text and not text.endswith("\n") else "") + "\n[registry]\n" + key
elif header is None:
    sys.exit(f"{path} defines registry without a [registry] header: set {key.strip()} in it by hand")
elif old is None:
    lines.insert(header + 1, key)
    text = "".join(lines)
else:
    end = next((i for i in range(header + 1, len(lines)) if lines[i].lstrip().startswith("[")), len(lines))
    found = [i for i in range(header + 1, end) if re.match(r'\s*"?global-min-publish-age"?\s*=', lines[i])]
    if len(found) != 1:
        sys.exit(f"{path} sets global-min-publish-age in a way this script does not change: set {key.strip()} in it by hand")
    lines[found[0]] = key
    text = "".join(lines)
if tomllib.loads(text)["registry"].get("global-min-publish-age") != want:
    sys.exit(f"could not set global-min-publish-age to {json.dumps(want)} in {path}")
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(text, encoding="utf-8")
if old is not None:
    print(f"global-min-publish-age was {json.dumps(old)}; set to {json.dumps(want)} in {path}")
PY
    ); then
      [ -z "$changed" ] || { echo "$changed"; note ok cargo-config "$changed"; }
    else
      note FAILED cargo-config "global-min-publish-age is not \"1 day\" in $config; see $LOG_DIR/rust.log"
    fi
  fi
  # The nightly toolchain with Miri. A failure here gets a note of its own and does not fail this step, whose success (rust_ok in Main) stands for the stable toolchain, which the source builds of refused downloads need.
  if ! timeout 240 rustup toolchain install "$RUST_NIGHTLY" --profile minimal --component miri --component rust-src --no-self-update; then
    note FAILED rust-nightly "$RUST_NIGHTLY with miri and rust-src could not be installed; see $LOG_DIR/rust.log"
  # cargo miri setup builds Miri's copy of the standard library once; it downloads the standard library's own dependencies from crates.io.
  elif ! timeout 200 cargo "+$RUST_NIGHTLY" miri setup; then
    note FAILED rust-nightly "$RUST_NIGHTLY is installed, but cargo miri setup failed, so Miri cannot run yet; see $LOG_DIR/rust.log"
  else
    note ok rust-nightly "$RUST_NIGHTLY (fuzzing and Miri)"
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
# pip-audit, which the supply-chain checks of every repository run (work package X-003), from the docs repository's hash-pinned .github/supply-chain/pip-audit-requirements.txt, installed by its scripts/dev-setup.sh --pip-audit as wheels only. In sessions without the docs repository this does nothing.
if [ -x /home/user/docs/scripts/dev-setup.sh ]; then /home/user/docs/scripts/dev-setup.sh --pip-audit >/var/log/bayandocs-setup/pip-audit.log 2>&1 || echo "pip-audit setup failed; see /var/log/bayandocs-setup/pip-audit.log"; fi
exit 0
