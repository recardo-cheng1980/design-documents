# SR-02-31-1 evidence

Paired [review](../../sr-02-31-1-deterministic-output-verification-2026-12-21.md).

Read effective local/remote rsyslog configuration and systemd restart/watchdog
properties through the trusted DUT SSH/ADB control path. Submit a unique normal
systemd-cat event and search the bounded tail of /var/log/unified.log. Compare
installed forward runner and unified Host config hashes to owning source.
The measured snapshot confirms a new local marker, active services, the bounded
queue configuration and two source matches.

SSH CA readiness is a same-day read of actual plane paths; real LAN certificate
SSH is separately recorded in the SR-02-28 report. Historical fault results are
explicitly distinguished from current observations in verification-coverage.json.
No new production fault test or external-output actuation was performed.

## Side Effects & Caveats

The ordinary marker creates a normal local log and may be forwarded. Services,
network rules, credentials, firmware and physical outputs were not changed.
Partial implementation is confirmed; complete output/failure/recovery acceptance
coverage remains pending. SELinux was excluded by user instruction.
