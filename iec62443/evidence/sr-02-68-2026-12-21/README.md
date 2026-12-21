# SR-02-68 ACL capability verification

Paired [review and plan](../../sr-02-68-general-purpose-communication-verification-2026-12-21.md).
Use the IQ9075 SSH-to-remote.dut and ADB workflow described below.

1. Connect through `remote.dut` and ADB to DUT `12da8485`. Transfer
   `verify-acl-capability.py` to `/tmp/sr68-verify.py`; run
   `python3 /tmp/sr68-verify.py`. Requires root, existing active Zone Firewall,
   nft, dmcli, Python, veth/network namespace and IP forwarding enabled.
2. The script saves public baseline state and backs up the firewall configuration
   to an owner-only temporary directory under `/run`. It aborts on fixture
   name/address conflicts. No credentials or configuration backup are printed.
3. T68.1: CLI creates two fixture zones and a narrowly scoped ACCEPT policy.
   Six routed TCP echo sessions must succeed before restrictive rules are applied.
4. T68.2: CLI configures DROP to `.2` on TCP 25/587/5222/443. Four new
   sessions must time out; the generated DROP counter must increase by at least four.
   Request `Device.X_WNC_Firewall.RefreshHitCount=true` and wait for the
   asynchronous refresh; CLI HitCount must match nft. Its normal update interval
   is 60 seconds, so an immediate cached GET is not a fresh counter measurement.
   T68.3: `.2:8443` and `.3:443` must still return the exact echo payload.
5. T68.4: Disable DROP through CLI and verify all six succeed.
   T68.5: Re-enable and verify the same four failures and two successes.
   Every connection uses a distinct source port to test new sessions.
6. T68.6: finally cleanup deletes test rows, restores the original configuration,
   restarts only Zone Firewall to restore in-memory review metadata, deletes
   temporary namespaces/veths and listener processes. Configuration, existing
   policies and all baseline-active services must be restored.
7. Expected exit 0 with `SR68_RESULT=` JSON reporting `passed: true` and all
   cleanup checks true. A failed prerequisite/test/cleanup returns exit 1.
   Save observed JSON as `packet-test-result.json`; this file is evidence,
   not a fixture to be replayed as a test result. Inspect service journal and
   AVC metadata in that result. The script has bounded subprocess timeouts
   and a 210-second execution alarm; do not kill it during finally cleanup.

The test recognizes this DUT's dmcli success message rather than assuming exit
status 0; successful operations also return 1. Added rows are reported as
`Device.X_WNC_Firewall.<table>.<instance>. is added.`. Preflight parser observations
are retained separately and are not ACL packet-test failures.

Observed final run: 2026-12-21 16:50:45–16:51:13 UTC+8, **24/24 sessions
PASS**, nft DROP counter 0→8, refreshed CLI HitCount=8, seven cleanup
checks true, five baseline services active. Kernel journal lookup succeeded
with zero AVC denial records in the test interval. See
[packet-test-result.json](packet-test-result.json) for actual CLI operations,
rendered rules, packet outcomes, journal and cleanup evidence.

## Side Effects & Caveats

Temporary CLI changes reset default-rule review metadata; the original file and
service reload restore it. Firewall restart can reset counters and flowtable state.
The test uses synthetic software peers and public fixture addresses, with actual
TCP sessions through the DUT's forwarding/firewall hooks. It proves configured
IP/port ACL enforcement, not application inspection or physical NIC ingress.
SELinux is recorded for diagnostics and excluded from the user's assessment scope.
