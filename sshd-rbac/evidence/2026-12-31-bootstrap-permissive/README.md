# Bootstrap SSH Permissive AVC collection — 2026-12-31

## Scope and result

- Dev DUT ADB 12da8485, boot 63fe3abf-864c-4445-8c44-ea8e8d96175d, firmware cee75dee479_20261230_092718, running trial-policy SHA-256 6ed4122d8a69e871133232a293ab1c84102e5bc9f8f3d242ce2b7981bd0e1eb6.
- Stage: Bootstrap/Restored; factory SSH trust absent, KMS phase bootstrap. Tests originated from remote.dut on the LAN. Ten user certificates came from the official signing API.
- The [96-case matrix](cases.json) matched its Bootstrap expectations: 20 successful logins, 52 first-hop rejections, 16 target-hop rejections, and eight LDAP workflows blocked before the first hop. A blocked first hop does not test the target.
- All SSH cases ran in Permissive using the same live candidate. The original password-age and password-gate records were restored exactly; the LDAPS-only network isolation was removed. Audit kernel lost was 0 before and after. The DUT returned to Enforcing, and boot default remained Enforcing.
- This is a live, on-the-fly test, not a packaged image, a fresh-boot test, or Enforcing acceptance. The staged zone root files are bind mounts that do not survive reboot.

## Required first-boot follow-up

- [x] Before rebuilding, simulate a fresh TPM and empty zone, audit and cfgmgmt directories together on one boot-default Enforcing boot. On boot 0fc0ca29-5c41-4c6a-98a5-55c3e8a95f3b, KMS generated new OT, DMZ and MQTT bootstrap keypairs; audit key provisioning, MQTT revocation refresh and all three zones succeeded. Audit lost was 0 after five minutes. This was a controlled reset, not a UFS flash.
- [ ] Complete Enforcing SSH login verification and review the guest Mosquitto credential-service failures; active SSH services alone do not prove login succeeds. Complete the remaining full-boot acceptance checks.
- [ ] After deployment, separately verify the packaged image's first boot. Record whether the empty state came from a full UFS flash or controlled reset; a simulation does not prove all flash-created directories were empty.

## Evidence

[Complete AVC lines](avc-complete.log) contains all 6605 AVC denial lines in the captured journal window, including unrelated services, test-fixture operations, duplicates and two Enforcing-mode lines. The other 6603 lines show permissive=1. Line endings from the ADB transport were normalized; the AVC records are otherwise unfiltered. SHA-256: 2f8b9248363e3d59f11a65388e3e62967112f039d29a20bb65b68316e19264ee.

[Grouped AVCs](avc-groups.csv) lists 442 source-domain, target-type, object-class, permission and mode combinations; counts are journal lines, not unique kernel events. The complete snapshot and an independently streamed capture had identical AVC-line multisets. No journal suppression message was observed. Kernel audit loss 0 and journal checks do not prove coverage outside this test window. The full, unfiltered journal also includes unrelated system records and remains in protected local storage, not this public repository.

## Initial review

- Password verification hit virtd_lxc_t denials on chkpwd_exec_t:file for execute, open and read. The corresponding earlier Enforcing attempts for DMZ and IT failed while unix_chkpwd execution was denied. Existing policy allows sshd_t to execute chkpwd_exec_t and transition to chkpwd_t; the OverlayFS mount credential is checked separately. Investigate the least-privilege mount and execution design and its full neverallow implications.
- sshd_t and chkpwd_t encountered runtime-directory, logging, inherited descriptor and socket denials. Check target labels and distinguish login-required operations from optional diagnostics before proposing a rule.
- The collection includes systemd_user_runtime_dir_t, systemd_logind_t, DMZ transit and test observer events. Some virtd_lxc_t/shadow_t records involve python3 and chage in the temporary account-age fixture. They are not evidence that the LXC domain should receive general shadow access.
- Review each operation, label, domain boundary and neverallow constraint before adding only justified permissions. This report does not prescribe automatically granting the grouped AVCs.

Reference: [SSH three-stage test cases](../../ssh-three-stage-test-cases-20261218.md).
