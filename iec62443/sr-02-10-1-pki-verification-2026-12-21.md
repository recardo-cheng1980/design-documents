# SR-02-10-1 PKI verification — 2026-12-21

Apply Status: **已實施 Applied**. Core PKI implementation and commissioned DUT
interoperability are verified; complete WebUI and lifecycle end-to-end coverage
remains pending. This updates only SR-02-10-1; it does not reclassify other rows.

ID33 v0.4 `標準 from Standard!A15` maps this item to CR 1.8. Source HEAD is
`f732f5b279536c4b2d5991156bf50baf577f0e5c`. DUT ADB `12da8485`, SoC `1347938443`,
OSTree `ef7cca03a62557fa9db39acf25baa2a218b5927f9c585a424a5b50e762f35ffa`.
Seven relevant installed files match their owning source by SHA-256. The DUT is
commissioned and selects `/etc/.tpm2_pkcs11-commissioned`; OT/DMZ broker identities
retain the separate bootstrap store by design.

| Verification | Result | Evidence |
|---|---|---|
| Source hashes, lifecycle, seven certificate chains/purposes/lifetimes, TPM public-key match and private-key signatures | PASS | [DUT](evidence/sr-02-10-1-2026-12-21/dut-review.json) |
| Installed upload helper: nonce binding, ready replay, publication before validation, malformed certificate, valid publication/mode, overwrite rejection | 6/6 PASS in an isolated directory | [Import](evidence/sr-02-10-1-2026-12-21/import-helper-tests.json) |
| Actual KMS MQTT broker client fingerprint matches the DUT operational leaf | PASS | [MQTT peer](evidence/sr-02-10-1-2026-12-21/current-mqtt-peer.json) |
| DMZ/IT live LDAPS reader binds and SIEM client-signed/server-verified TLS to logs.csyang.org:514 | PASS, exit 0 | [LDAPS/SIEM](evidence/sr-02-10-1-2026-12-21/live-ldap-siem.json) |
| ACS client-signed TLS 1.2 with hostname/chain verification to acs.csyang.org:8754 | PASS, exit 0 | [ACS](evidence/sr-02-10-1-2026-12-21/live-acs-tls.json) |
| Existing host negative-validation, phase, identity and rotation/recovery suites | 23 passed scenario groups | [Host tests](evidence/sr-02-10-1-2026-12-21/host-tests.txt) |

## Limits and Side Effects & Caveats

Live WebUI authorized upload, role/CSRF negatives, imported bundle mismatch and
full lifecycle end-to-end recovery/rotation remain pending. Source authorization
and bundle-key checks were reviewed; the live helper tests do not replace those
WebUI tests. ACS was an OpenSSL client handshake, not an actual agent CWMP Inform.
LDAPS reader binds do not prove the full SSH user matrix; a SIEM handshake does
not prove event receipt. The absent `/nvram/certs` store is not evidence that the
installed on-demand import capability is absent. Optional WebUI CSR-generation
features are disabled and were not claimed as verified.

SELinux was explicitly excluded from this item by the user; the DUT was already
permissive and no enforcing readiness claim is made. This review did not reset,
flash, restart services, change production trust or replace/revoke identities.
Temporary public artifacts, TPM diagnostic operations and LDAP/TLS sessions
produce normal test/network records. Other ID58 historical evidence is retained
and must not be read as a new verification of those rows.
