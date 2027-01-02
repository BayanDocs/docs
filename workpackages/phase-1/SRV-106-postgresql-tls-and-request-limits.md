# SRV-106: TLS to PostgreSQL, and request limits, before the first accounts

| Field | Value |
|---|---|
| Phase | 1 — Faithful Viewer |
| Stream | SERVER / SECURITY |
| Repository | bayan-server, and a small docs pull request for the note to ADR-0028 |
| Attach to session | bayan-server, docs |
| Size | M |
| Depends on | SRV-001, SRV-003 |
| Unblocks | SRV-101, SRV-102 |
| Status | Kept in the [work package index](../README.md) |
| Requirements | SEC-01, SEC-05, SEC-12, SEC-13, OPS-01, OPS-02, OPS-05 |
| Decisions | ADR-0006, ADR-0015, ADR-0017, ADR-0028 |
| Specs | [threat-model.md §4.6](../../specs/threat-model.md#46-infrastructure-elements) (IE7) and [§10.1](../../specs/threat-model.md#101-requirements-for-every-endpoint) (B4, B6, B10) |

## Context

Large deployments keep the server's metadata in PostgreSQL, usually on another machine, and the connection to it is not encrypted yet. That is documented, and it does little harm while the database holds no accounts. SRV-101 will store accounts, sessions and devices there, while the drafts left the encryption to SRV-102, which may come later. [M10 of the architecture review of 2026-10-27](../../plan/reviews/2026-10-27.md#m10-postgresql-the-plan-lets-account-data-arrive-before-tls-and-the-tls-defaults-are-not-fixed) asks for the other order, so this work package takes the encryption out of SRV-102 and comes before both.

[ADR-0028](../../adr/0028-server-tls.md) has already decided how: with rustls, an implementation of TLS in Rust, which leaves the cryptographic operations to the library AWS-LC, and with certificates that are always verified. What is new is that the certificates of public authorities can come from the operating system. When the ADR was written, the database driver sqlx offered AWS-LC only together with a list compiled into the program (`webpki-roots`); sqlx 0.9.1, which bayan-server pins, can use the system's list, which the ADR prefers wherever a library can.

[L5 of the same review](../../plan/reviews/2026-10-27.md#l5-server-hardening-before-the-phase-1-endpoints) names four small gaps in the server's limits and messages. They belong here too, because they matter from the first endpoint on that strangers can reach.

## Objective

However it is configured, the server never talks to a PostgreSQL on another machine without encryption and a verified certificate. And before the first endpoint for accounts exists, every route has a small limit for the size of a request, the number of connections is bounded, a panic is reported in the structured log, and a mistyped web folder is noticed.

## Scope

### In scope

- **First, a short note to ADR-0028.** `aws-lc-sys`, the crate that brings AWS-LC, lists the crate `cmake` as a build dependency, and `cmake` needs the crate `cc`. Neither can be switched off. The ADR (decision 2) allows `cc` only for `libsqlite3-sys` and `aws-lc-sys`, and does not name `cmake`, which `deny.toml` bans today. So a pull request in docs adds a dated note to the ADR, and to its row in the index: `cmake` is allowed for `aws-lc-sys` only, and `cc` also for `cmake`. The reason: `aws-lc-sys` always brings these small Rust crates along, but its standard build uses only the C compiler, so no native code besides AWS-LC comes into the server. **Until this note is accepted, `deny.toml` does not change and the TLS part is not merged.** The limits and messages below (L5) do not wait for it.
- **TLS with rustls and aws-lc-rs**, through sqlx's feature that reads the operating system's certificate store (`tls-rustls-aws-lc-rs-native-roots`). Key exchange that is also safe against a later quantum computer (X25519MLKEM768) is preferred, as ADR-0028 decides; rustls does that by itself from version 0.23.48 on. `webpki-roots` does not come into the build, so the licence exception that ADR-0017 allows for it is not used.
- **Two modes instead of six.** `verify-full`, which checks the certificate and the host's name, is the default and the only mode for a PostgreSQL on another machine. Without TLS the server connects only on its own machine, through a Unix socket or a loopback address, where that is the default. The driver's other modes fall back to plain text or skip one of the checks, so the server refuses to start with them, whether they come from the URL or from `PGSSLMODE`.
- **The decision follows the connection, not the host's name in the URL.** A `hostaddr` or `PGHOSTADDR` that names another machine leads the connection there, also for `localhost`, so the connection needs TLS. A Unix socket wins over both. The server decides after every source has been read, by what the driver will really use.
- **A private certificate authority:** a setting that names a PEM file, whose certificates are added to the system's list. SRV-101 and SRV-102 need the same for identity providers and object storage, so name it for the server and not for the database (suggestion: `BAYAN_TLS_CA_FILE`). The driver's own ways keep working: `sslrootcert`, `ssl-root-cert` and `ssl-ca` in the URL, and `PGSSLROOTCERT`. Any of them together with the server's setting is refused.
- **A check at start:** when the connection uses TLS, the server makes sure that it has at least one certificate authority, from the system's list or from a file that the operator names. Otherwise it stops with a clear message.
- **A certificate bundle in the container image,** copied from the pinned builder image, so that the monthly dependency session renews it together with that image. Its licence is checked as ADR-0017 requires, and the smoke test lists the file.
- **The dependency policy,** in `deny.toml` and, in the same way, in `spikes/mls/deny.toml`, once the note is accepted: `aws-lc-sys` is allowed, `cmake` for it alone, and `cc` for `libsqlite3-sys`, `aws-lc-sys` and `cmake`. Everything else that is banned stays banned.
- **Limits and messages (L5):**
  - Every route has a limit of its own for the size of a request's body, whether its handler takes the body as a whole or reads it as a stream: a small default (64 KiB is a good start) that a route can raise where it is defined. The operator's setting remains the upper bound.
  - The number of open connections is bounded by a new setting. The server accepts a new connection only once a place is free. Until then the connection waits in the operating system's queue, and the open ones go on undisturbed.
  - An answer that makes no progress for a set time, because the client does not read it, ends its connection and frees the place. That time is a new setting too. Without it, a few such clients could take every place and shut everyone else out, the health check included.
  - A panic becomes one line of the structured log. It names the place in the code but leaves out the panic's message, which can quote a request. The client gets `500 Internal Server Error` without details if the answer has not begun; otherwise its connection closes.
  - The server refuses to start when `BAYAN_WEB_DIR` does not name a folder with an `index.html`.
- **The documentation:** `docs/configuration.md`; `docs/deployment.md` with both ways to run PostgreSQL in another container (a shared folder for its Unix socket, or TLS with a private authority), with PostgreSQL's `ssl_groups` setting for post-quantum key exchange, and with the image's new content and size; the `postgres` profile of `compose.yaml`, which must keep working; and the sections of `AGENTS.md` on the container and on native code.

### Out of scope

- TLS to object storage (SRV-102) and to identity providers (SRV-101), and HTTPS for clients, which ends at the reverse proxy (ADR-0028, decision 4).
- Rate limits and quotas per address, account or device (B5 of the threat model's §10.1), which come with the endpoints they protect.
- Accounts, new tables and WebSockets.
- The security headers, and the FIPS build of AWS-LC.

## Deliverables

- The note to ADR-0028, in a pull request in docs that is opened first.
- The limits and messages (L5), with their tests, in a pull request of their own, because they wait for nothing.
- TLS, the choice of the mode and the new settings, with their tests, and the certificate bundle in the image.
- Both `deny.toml` files and the documentation named above.
- In the pull request for TLS, the build time and the image size before and after, as ADR-0028 asks.

## Acceptance criteria

- [ ] AC-1 Against a real PostgreSQL with TLS, in CI's PostgreSQL job, the server connects when the private authority is configured and the certificate names the host, and PostgreSQL itself reports the connection as encrypted (`pg_stat_ssl`). It does not connect when the authority is unknown, when the certificate names another host, or when PostgreSQL offers no TLS.
- [ ] AC-2 A stand-in for a PostgreSQL that refuses TLS receives nothing after the driver's request for TLS, and in particular neither a user name nor a password. One that accepts TLS sees X25519MLKEM768 offered as the first way to exchange keys.
- [ ] AC-3 A mode other than the two stops the server at start, and so does `disable` for another machine or a value that the driver cannot read. The error names the setting and the allowed values. Tests cover the URL's spellings (`sslmode`, `ssl-mode`) and `PGSSLMODE`.
- [ ] AC-4 Tests go through the ways in which a connection finds its target: a host name, loopback addresses of IPv4 and IPv6, `localhost`, the URL's parameter `host` and a `PGHOST` that name another machine, `hostaddr` and `PGHOSTADDR` that differ from the host, also with `localhost`, a Unix socket from the URL and from `PGHOST`, and one that the driver finds by itself. None of them leads to an unencrypted connection to another machine.
- [ ] AC-5 No error and no log line, at any level, contains a part of the URL, of a certificate or of a key; the tests of the log cover the new failures.
- [ ] AC-6 The image gains exactly one file, the certificate bundle. CI shows that the server inside the image gets past its check for a certificate authority, and that it stops there when `SSL_CERT_FILE` names a file that does not exist. The two `deny.toml` files stay identical and allow `cmake` for `aws-lc-sys` only and `cc` also for `cmake`, as the accepted note to ADR-0028 says, and AWS-LC is built from the crate's own copy with the C compiler alone. `cargo deny` passes in both workspaces without a new licence exception, and the vulnerability scan of the image has no unexplained finding.
- [ ] AC-7 Tests with routes of their own, one whose handler takes the whole body and one whose handler reads it as a stream, show that a body just above the default gets `413 Payload Too Large`, that a route can raise its own limit, and that no limit exceeds the operator's setting, with and without a `Content-Length` header.
- [ ] AC-8 With the bound set to a small number and many more clients, the test counts the connections that the server holds and never finds more than the bound. One more is served only after another has ended, the open ones are not disturbed, and the server still stops within its grace period. A client that reads nothing and one that reads a byte per second lose their connections after the set time, and their places are free again. One that reads steadily gets its whole answer, even if that takes longer than the set time.
- [ ] AC-9 After a panic in a request handler, the client gets that `500` with the usual security headers, and after one in an answer that has begun, its connection closes. Each time, the log has exactly one line about the panic, in the configured format, with the place in the code and without the message; nothing else is written to standard error, and the server goes on answering.
- [ ] AC-10 A `BAYAN_WEB_DIR` that does not exist, is no folder or has no `index.html` stops the server at start with an error that names the setting.
- [ ] AC-11 Every new setting has its environment variable, its TOML key, its validation, a test and a row in `docs/configuration.md`. `docker compose --profile postgres up --build` works as before.
- [ ] AC-12 `cargo xtask verify`, `cargo xtask test-postgres`, the container build and its smoke test pass, and every new crate is justified in the pull request.

## Verification

`cargo xtask verify`; `cargo xtask test-postgres` against a PostgreSQL with TLS; the container build with `scripts/container-smoke-test.sh`; the `postgres` profile of `compose.yaml`; links to the CI runs.

## Notes and pitfalls

- What the driver's modes do (sqlx-postgres 0.9.1, `src/connection/tls.rs`): `allow` behaves like `disable`; `prefer`, the default, goes on in plain text when PostgreSQL offers no TLS; `prefer` and `require` accept any certificate; `verify-ca` does not check the host's name. An unreadable `PGSSLMODE` silently becomes `prefer`. So the server sets the mode itself, as the last step.
- The driver tells its caller which host and socket it will use, but it has no getter for the `hostaddr`. Only the URL that its `to_url_lossy()` returns contains it, and that URL contains the password too, also one from `PGPASSWORD`, so it never reaches an error or a log. Check for a socket first, because the function panics, with the user's name in its message, when the socket's folder comes from `PGHOST` or from the driver's own search. Only when nothing points to another machine does the server hand the driver the loopback address (with its setter `hostaddr`), for `localhost` too; then no other source can lead that connection elsewhere. With TLS, `hostaddr` is harmless, because the certificate is still checked against the host's name.
- The driver switches rustls's default features off. Before version 0.23.48, rustls preferred X25519MLKEM768 only with one of them, so look at the version that `Cargo.lock` gets. In a test, rustls's own `Acceptor` reads which groups a client offers.
- When the system's certificate list cannot be read, the driver only warns, through the crate `log`, which the server's log does not record. A PEM file without a certificate adds none, without a word. Every certificate then fails as one from an unknown issuer, hence the server's own check at start. Say in its message what the operator can do. The crate that reads the list (`rustls-native-certs`) also obeys the variables `SSL_CERT_FILE` and `SSL_CERT_DIR`; document that.
- By itself, the build script of `aws-lc-sys` can fall back to CMake, and it links an AWS-LC that it finds installed on the machine. Two variables rule both out: with `AWS_LC_SYS_CMAKE_BUILDER=0` it uses only the C compiler or fails, and with `AWS_LC_SYS_USE_SYSTEM=0` it compiles its own copy (read in version 0.48.0). Set both for every build, so that the reason in the note to ADR-0028 always holds, for example in `.cargo/config.toml` beside `SQLX_OFFLINE`, and there with `force = true`, because otherwise a value that is already set wins. The script also reads a form of each variable that ends in the target's name, and prefers it. The builder image has no CMake, so a successful build there shows that it was not needed.
- `ring`, which ADR-0028 keeps banned, will stand in `Cargo.lock` although no build compiles it, and `cargo deny` rightly does not complain.
- Generate the test certificates when the tests run. A committed certificate expires one day, and a committed private key sets off every secret scanner.
- The `postgres` profile connects to another container, which is another machine in the sense of this work package. A volume that both containers share for PostgreSQL's socket folder keeps it simple and needs no certificate. The gate's own PostgreSQL tests and `cargo xtask sqlx-prepare` connect to a loopback address and keep working as they are.
- For the default of the connection bound: PERF-07 asks for 5,000 connected clients per server, and every connection takes a file descriptor. Say in `docs/configuration.md` what the container's health check sees when the bound is reached.
- hyper has no limit for an answer that stands still, so the server has to watch its own writes. It sees progress only in large steps, because Linux takes more data for a connection only once about a third of its send buffer (up to 4 MiB by default) is free again. In a trial with a limit of 10 seconds, a client that read 128 KiB per second was cut off too, and one with 256 KiB per second was not. So choose a generous default, and say in `docs/configuration.md` which speed it asks for.
- axum's `DefaultBodyLimit` works only where a handler takes the body through one of axum's extractors (`Bytes`, `Json` and the like). A handler that reads the stream itself needs a limit around the body, and without a `Content-Length` it has to turn the limit's error into the `413` itself.
- Only the panic hook learns the place in the code, so the log line comes from there. tower-http's ready-made handler for panics (`CatchPanicLayer::new()`, read in version 0.7.1) logs the panic's message, which AC-9 forbids: give the layer a handler of your own (`CatchPanicLayer::custom`), and put it inside the layer of the security headers.

## Escalate if

- A new crate or the certificate bundle has a licence that ADR-0017 does not allow, or a known vulnerability.
- The two modes are too few for a deployment that the documentation supports today and that neither the socket nor a private authority serves.
- The note to ADR-0028 is not accepted, or another change to an ADR seems necessary.
