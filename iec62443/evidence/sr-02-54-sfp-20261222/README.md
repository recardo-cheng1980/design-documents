# SR-02-54 SFP inventory read-only verification

Paired [review and documentation plan](../../sr-02-54-sfp-inventory-review-2026-12-22.md).
Use the project SSH-to-remote.dut and ADB workflow.

1. Check `systemctl is-active ccsp-sfp-agent CcspWebUI`,
   `dmcli eRT getv Device.X_WNC_SFP.`, runtime interface and `/dev/i2c-sfp`.
   dmcli success output is authoritative because its process can exit 1 on success.
   Observed agent/Web active, eth0, alias i2c-0, ModulePresent=false, Status=NoModule.
2. Read only the known SFP identity byte:
   `i2cget -y 0 0x50 0x00`. Observed read failure; no scan, dump or register write.
   `ethtool -m eth0` is not an alternative validated path: driver reports
   no EEPROM access and module read returned ENXIO.
3. Transfer [verify-web-cli.py](verify-web-cli.py) through SSH and ADB; execute
   `python3 /tmp/verify-web-cli.py` on DUT. Expected HTTP 401 unauthenticated,
   HTTP 200 with isolated synthetic session, 11 common fields matching CLI,
   temporary_session_removed=true, services_after=[active,active]. Observed all.
   `live_ddmi_readings_verified=false` is a limitation, not a passing optical test.
4. Compare installed endpoint/DM XML to source, and agent SHA-256 to the packaged
   binary. Observed exact matches. Check corresponding compile command for
   FEATURE_SFP_DDM and installed poll function calls: both show DDMI disabled.
   Evidence: installed-file-hashes.json, ddmi-build-confirmation.json,
   build-compile-options.json and installed-agent-poll-disassembly.txt.
5. Host check: run `python -m pytest -q -p no:cacheprovider
   meta-wnc/tests/static/sfp/test_sfp_status_contract.py`; observed 8 passed.
   Source contracts do not establish physical module behavior.

## Side Effects & Caveats

Read-only product checks with a disposable synthetic session for loopback HTTPS
GET. No credentials, production sessions, I2C control registers, services or
configuration are modified. Session files are removed in finally. The absence
of readable module data may also require hardware inspection; agent NoModule
alone does not prove the slot is physically empty. Zero DDMI values while
Supported=false must not be interpreted as valid measurements.
