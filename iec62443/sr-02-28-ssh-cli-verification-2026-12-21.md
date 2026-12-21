# SR-02-28 SSH CLI verification — 2026-12-21

Apply Status: **已實施 Applied under the user's revised CLI-only scope**.
The user explicitly accepted script/SSH CLI diagnostics without a WebUI dashboard.
This scope update is recorded in both ID58 documents.

All SSH sessions originated on the separate LAN client `remote.dut`
(`T1-1-1-Q-64933`), using current-plane User1 hostadmin credentials:

```text
LAN → DUT 192.168.1.1:2220 / DMZ → controlled transit → Host 172.31.0.1:22
```

In the Host custom shell, `help` exposed `diagnose security status`. The actual
command returned all 29 statuses and explanatory warnings: **15 PASS, 13 WARNING,
1 DISABLED**; SSH exited 0. `diagnose security status --json` was rejected by the
restricted shell. Protected audit recorded `hostctl diagnose security status`,
`command.completed`, `event_result=success`.

The underlying installed collector is `/usr/sbin/security-overview`. Both it and
the Host shell match owning source by SHA-256 at
`f732f5b279536c4b2d5991156bf50baf577f0e5c`. Snapshot time is
`2026-12-21T07:06:46Z`, schema 3, `read_only_local`, with no collection-budget
exhaustion. Monitoring scope and verification limits are retained per function.

| Evidence | Result |
|---|---|
| [Actual SSH terminal output](evidence/sr-02-28-cli-2026-12-21/ssh-cli.log) | 29 statuses, warning reasons and extra-option rejection |
| [LAN SSH result](evidence/sr-02-28-cli-2026-12-21/ssh-result.json) | Actual client/path/account; exit 0 |
| [Collector and audit](evidence/sr-02-28-cli-2026-12-21/collector-and-audit.json) | Source matches, completed snapshot, protected success audit |
| [Cleanup](evidence/sr-02-28-cli-2026-12-21/cleanup.txt) | Private LAN test keys removed |
| [Document consistency](evidence/sr-02-28-cli-2026-12-21/document-validation.json) | MD/XLSX fields and coverage match; unrelated practices preserved |

## Side Effects & Caveats

WARNING reports monitored function findings, including Secure Boot, initial
password changes, internal MQTT readiness and measured-boot evidence. Local
PASS does not prove independent LDAP user login, ACS Inform, MQTT delivery,
SIEM receipt or physical-ingress tests. Those remain component-specific checks.

No product source, service settings, password age/gates, firmware or production
trust/identity was changed. Two short-lived authorized test client certificates
were issued; temporary private keys were removed. The collector updated its
normal owner-only snapshot and wrote normal audit/network records. WebUI and
SELinux were excluded by the user's current assessment instructions.
