# SR-02-37 factory IDevID verification — 2026-12-21

**Apply Status：已實施 Applied。**

原表的「工廠 CSR、CA 簽發與佈建驗收流程尚無證據」已不適用。本次新映像
完成 provision，DUT 保存 CSR 與 IDevID；已獨立驗證簽發鏈、SoC 身分、
CSR/certificate/TPM key 匹配及私鑰持有，並與實際 KMS server peer 比對。
證據範圍是工程 DUT 上的授權 factory provisioning 流程。

## Source workflow

1. `kms-certctl create-idevid-csr <device-id>` 要求 root，透過唯一 KMS writer
   請求工廠 IDevID。KMS 使用 `tpm2tss-genkey` 建立 RSA-2048 TPM-wrapped
   key，再使用 TPM provider 產生 SHA-256 CSR。已存在 key 時拒絕覆寫。
2. `03-provision-idevid.py` 保存 public factory CSR，驗證 CSR signature 及
   CSR/TPM public-key match，使用授權的 `X-IDevID-Issue-Key` 請求 issuer。
3. Provisioner 驗證 certificate subject 與 DUT device ID、clientAuth chain
   與 certificate/TPM key match，再以避免覆寫的發布流程安裝 certificate。
4. 完整驗證與相關 factory trust 準備後，才發布 `.provisioned`／`.ready`
   markers。工廠 material 位於 `/var/persist/idevid`，與 bootstrap PKCS#11
   store 分離。

來源：
`meta-wnc/recipes-security/kms-cert-manager/files/kms-cert-manager.py`、
`meta-wnc/recipes-security/kms-cert-manager/files/kms-certctl`、
`tests/provisioning-operator-scripts/03-provision-idevid.py`。

## DUT verification

| 項目 | 結果 |
|---|---|
| DUT SoC serial | `1347938443` |
| 保存的 CSR | `/var/persist/idevid/idevid-csr.pem` 存在，signature valid，CN 與 certificate 相同 |
| 工廠 key | `/var/persist/idevid/idevid-key-wrapped.pem`；TSS2 PRIVATE KEY 格式；root:root 0600 |
| IDevID certificate | `/var/persist/idevid/idevid-cert.pem` |
| Subject／DNS SAN | `kms-1347938443.provision.csyang.org` |
| Issuer | `IDevID Root CA`；independently pinned factory CA SHA-256 相符 |
| Certificate chain/purpose/time | `openssl verify -purpose sslclient` 通過 |
| CSR、certificate、TPM SPKI | 三者一致 |
| 現有 TPM private key | 透過 TPM provider 簽章，certificate public key 驗證通過 |
| Key/CSR/certificate unchanged | 檢查前後檔案雜湊相同 |
| Provision acceptance | 本次 `provision.exit=0`；`.provisioned` marker 存在 |
| 實際 KMS peer | Provisioned 正常 KMS agent 的 server-side certificate fingerprint 與 DUT IDevID 相符 |
| Certificate expiry | `2027-12-21T05:56:49Z` |

Factory CA pin：
`d6fac034331e52c4c96037af4f970e50d5e0993f1ca8a7110e4224f065fb1fb4`。

Evidence：[factory verification](evidence/sr-02-37-2026-12-21/factory-identity-verification.json)、
[provision exit](evidence/sr-02-37-2026-12-21/provision.exit)、
[provisioned KMS peer](evidence/sr-02-37-2026-12-21/provisioned-kms-peer.json)。

## Side Effects & Caveats

本次只驗證現有工廠身分；沒有 restore、重新 provision、key/certificate
replacement 或 service restart。暫時 public CA fixture 與 signature/public
key 檢查不改 production trust，signature scratch directory 已清除；沒有
匯出私鑰。SELinux 依使用者指示排除。工廠／量產作業流程的組織驗收不在
這份工程 DUT 技術驗證範圍。

重測說明：[README](evidence/sr-02-37-2026-12-21/README.md)。
