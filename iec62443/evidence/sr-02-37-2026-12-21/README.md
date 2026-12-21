# SR-02-37 factory IDevID evidence

Paired [verification](../../sr-02-37-factory-idevid-verification-2026-12-21.md).

The measured current-DUT JSON confirms the preserved CSR signature, manufacturer
CA pin and certificate chain, device CN/SAN, CSR/certificate/TPM SPKI match, an
existing TPM private-key signature, owner/mode and before/after identity hashes.
The same-image provision exit is 0, with the acceptance marker present. The saved
actual provisioned KMS broker peer matches the DUT IDevID fingerprint.

Repeat through the trusted DUT SSH/ADB path using only existing factory material
and an approved public manufacturer CA fixture. Never print or export a private
key, replace factory identity, or restore the DUT for this read/sign verification.

## Side Effects & Caveats

The engineering-DUT technical provisioning flow is verified. Organizational
production-line certification is outside scope. Current verification changed no
factory files, services, lifecycle phase or production trust. Temporary public
signature/CA fixtures were used; SELinux was excluded by user instruction.
