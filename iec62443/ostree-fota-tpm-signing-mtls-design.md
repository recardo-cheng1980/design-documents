# IQ-9075 OSTree FOTA 的 TPM 發行簽章與 mTLS 下載設計

**狀態**　設計提案 · 2026-12-24

**工程基準**　IQ-9075 QLI 2.0，`3e7f554dcda799ad2883466b398bfea6b58ccd4a`。

FOTA 下載採用 `/etc/ostree/remotes.d/ota.conf`。發行端以硬體保護的發行私鑰簽署 OSTree commit 與 repository summary，DUT 下載時以自身 TPM 的裝置私鑰完成 mTLS。DUT 再用預先信任的 OpenPGP 公鑰驗證發行簽章。發行者授權、裝置下載授權與組態備份簽章各使用自己的金鑰及信任資料。[組態備份簽章與跨階段遷移設計](configuration-backup-signature-design.md)

```mermaid
flowchart LR
    S[發行主機 TPM] -->|簽署 commit 與 summary| R[OTA repository]
    R -->|mTLS 下載| D[DUT FOTA]
    T[DUT TPM] -->|TLS CertificateVerify| D
    P[受信任的發行公鑰] -->|驗證 commit 與 summary| D
```

## 現行 FOTA 與可行性

- Build 已以 GPG 簽署 commit，並在產生靜態 delta 後建立及簽署 summary。生產簽章目前可由設定指定；預設路徑可匯入工程用開發金鑰。DUT 端使用 `/etc/certs/ostree/wnc-ostree.gpg` 作為公鑰環。`meta-wnc/classes/ostree-gpg-sign.bbclass` · `meta-wnc/recipes-fota/wnc-ostree-image/wnc-ostree-image.bb`
- FOTA `qca9075_init_origin.sh` 會先用 `curl -k` 探測 repository 目錄，再寫入 `tls-permissive=true` 的 remote。`qca9075_precheck.sh` 用該 remote 下載 commit metadata，`qca9075_download.sh` 以 `ostree admin upgrade` 下載及準備部署。TR-369 有自己的 manifest 與 remote 建立流程，已支援嚴格 TLS 及固定 commit checksum。新的 mTLS 設定須在實際使用的入口生效。`meta-wnc/recipes-fota/wnc-fota/files/qca9075_init_origin.sh` · `meta-wnc/recipes-fota/wnc-fota/files/qca9075_precheck.sh` · `meta-wnc/recipes-fota/wnc-fota/files/qca9075_download.sh` · `meta-wnc/recipes-fota/wnc-fota/files/tr369-firmware.py`
- DUT 有 OSTree 2026.1（libcurl、GPGME）、curl 8.19.0／OpenSSL 3.5.6、PKCS#11 engine/provider 及 p11-kit client module。`wnc-fota-workers.service` 在 Enforcing 下以 `fwupgrade_t` 運行。OSTree remote 清單為空，DUT 維持 Bootstrap。這次唯讀檢查確認軟體元件，實際下載與硬體簽章仍需獨立驗收。
- OSTree 2026.1 的 curl fetcher 遇到 `pkcs11:` 私鑰 URI 會選擇 `pkcs11` ENGINE 和 `ENG` key type，現有 fetcher 也會自動追隨 redirect。curl 8.19 已有 `PROV` key type。可以先用現有 engine 驗證 PKCS#11 URI 的 mTLS 基本互通性；量產建議採專案已使用的 OpenSSL 3 provider／p11-kit 模式，並加上 FOTA 專屬的 remote 來源限制。[OSTree v2026.1 curl fetcher](https://github.com/ostreedev/ostree/blob/v2026.1/src/libostree/ostree-fetcher-curl.c#L887) · [libcurl 私鑰類型](https://curl.se/libcurl/c/CURLOPT_SSLKEYTYPE.html) · `meta-wnc/recipes-security/rsyslog-tpm-forward/files/rsyslog-forward-openssl.cnf`

## 發行端以 TPM 產生 OpenPGP 簽章

1. 由專用發行簽章主機生成 TPM P-256 發行簽章金鑰，驗證金鑰物件屬性及持有證明，發行對應的 OpenPGP 公鑰及核准指紋。CI 提交已核准的 release 作業到簽章主機；簽章程式只接受指定產品、分支及發行流程的 commit 和 summary。對待簽物件、發行 ID、核准者、指紋與結果留下稽核紀錄。需要硬體產生且自生成起不可匯出時，GnuPG `keytotpm` 不適用於這一步，因為它轉換的是已存在的軟體秘密金鑰。[GnuPG `keytotpm` 說明](https://www.gnupg.org/documentation/manuals/gnupg/OpenPGP-Key-Management.html)
2. 簽章主機以支援外部簽章的 OpenPGP 元件對 OSTree 實際使用的 commit 序列化 bytes 及最終 `summary` bytes 建構標準 OpenPGP detached signature。TPM 只執行 ECDSA 簽署，主機負責 OpenPGP 封包與 OSTree 封裝。commit 可用 `ostree_repo_append_gpg_signature()` 加入 `commitmeta`。`summary.sig` 使用 normal-form GVariant `a{sv}`，其中 `ostree.gpgsigs` 為 `aay` 的簽章清單。先驗證封裝與 OSTree 2026.1 互通。所有簽章在 commit metadata 封存、影像交付或遠端發行之前完成。先驗證新 repository 的 commit 及 summary，再原子發布完整版本。[OSTree GPG 簽章 API](https://github.com/ostreedev/ostree/blob/v2026.1/src/libostree/ostree-repo.h#L1243) · [summary 簽章封裝](https://github.com/ostreedev/ostree/blob/v2026.1/src/libostree/ostree-repo.c#L5316) · [OpenPGP 簽章格式](https://www.rfc-editor.org/rfc/rfc9580.html#section-5.2.4)
3. DUT 繼續使用 `gpg-verify=true` 及受保護的 `gpgkeypath`。啟用 `gpg-verify-summary=true` 前，先確認發行與快取路徑會同步提供有效 `summary` 和 `summary.sig`。輪替先部署核准的新公鑰，於重疊期簽署並驗證既有與新韌體信任，再退役舊金鑰。量產發布必須要求指定的發行 signer，遇到硬體或簽章錯誤就停止發布。TPM 的原始 ECDSA 簽章需要 OpenPGP 封裝才能由現行 OSTree GPG 驗證流程接受。

## Commissioned FOTA remote

採用使用者提供的 remote 結構。範例的 `ota.example.com`、金鑰物件及世代路徑由 FOTA 設定和 KMS 已驗證的身分世代填入。PEM 只存公開憑證與鏈，私鑰欄位使用 PKCS#11 URI。

```ini
[remote "ota"]
url=https://ota.example.com/repo
tls-client-cert-path=/run/fota/identities/generation-42/client-chain.pem
tls-client-key-path=pkcs11:token=kms-commissioned-fota;object=fota-client-a;type=private
tls-ca-path=/etc/ostree/certs/server-ca.crt
tls-permissive=false
gpg-verify=true
gpgkeypath=/etc/certs/ostree/wnc-ostree.gpg
gpg-verify-summary=true
```

1. KMS 在 `/etc/.tpm2_pkcs11-commissioned` 內建立 FOTA 專用 P-256 金鑰，透過限定的 Vault PKI 角色簽發 `clientAuth` 憑證，以核准的 SAN 綁定裝置身分。發行伺服器在 TLS 握手要求並驗證客戶端憑證、有效期及撤銷政策，再依裝置及發行頻道授權 repository 讀取。DUT 驗證設定的 CA 及 hostname。只在 `.commissioned`、commissioned selector、已發布身分與 broker 就緒以及 reset fence 狀態一致時啟用 remote。
2. 憑證、私鑰 URI、信任組合以同一不可變世代發布。URI 和環境只含金鑰參照，PIN 由 KMS 專用 broker 保管。初步互通測試使用現有 `ENG` 分支。量產候選在 `meta-wnc` 的 OSTree bbappend 新增明確的 `tls-client-key-type=PROV` 支援，在該模式下走 libcurl provider 路徑，保留現有檔案金鑰及 engine 選擇。服務專用 OpenSSL 設定只載入本機 p11-kit 遠端模組，將簽章請求交給專用 broker。
3. FOTA 依受保護設定原子產生 remote，取代現有 `curl -k` 探測和 permissive remote 產生方式。下載工作明確選擇 `ota`，待部署的 origin 也指向核准的 remote 和 ref。manifest 查詢、`summary`、commit metadata、objects 與 delta 請求都使用同一授權的 HTTPS 來源及 mTLS 世代。FOTA 的 mTLS fetcher 拒絕 redirect、未核准的 content URL／mirror／代理和跨來源使用憑證。來源、憑證、金鑰參照及驗證設定缺失就回報下載失敗。ACS／USP 提供的 URL 在發出 mTLS 連線前必須通過來源驗證。
4. 以已驗證 release 的確切 commit checksum 預檢、下載和部署，避免預檢後再次讀取可變動的最新 ref。若以外層 manifest 決定目標或路徑，須確認其來源、驗證 release 授權，並與已驗證 summary 的目標對應；沿用 TR-369 固定 checksum 的做法。下載完成後由部署程序確認核准 checksum 和現行信任政策，才更新部署。

## Enforcing 與 TPM 競爭控制

- 從 `fwupgrade_t` 進入專用 FOTA 下載域。該域只讀取批准的 remote、CA、公鑰環與身分參照，並可連 FOTA signer socket。broker 在獨立域執行，只透過 `tpm2-abrmd` 使用 FOTA token，限制讀取／簽章操作和 key ID。SELinux 規則涵蓋程序轉移、socket peer、D-Bus 及傳遞的 FD、必要的 SQLite 鎖檔。WebUI、zones、一般 shell 與部署程序的域均拒絕連線。實體 TPM 與 PIN 由下載域保持隔離。
- KMS 是 TPM 與 PKCS#11 持久狀態的單一寫入端。每個下載工作固定一致的憑證／金鑰世代，A/B slot 租約防止使用中的私鑰被回收。先沿用 TR-369 的 `--max-outstanding-fetcher-requests=1` 測試，broker 限制同時一筆 TPM 簽章，釋放 session 後再接下一筆。HTTP 資料傳輸不持有 TPM 操作鎖。正常輪替把新工作導到新世代；撤銷或 TPM reset 則停止工作及 broker，確認 session 和 lease 已清理才清除狀態。

## 實作範圍與驗收

1. Release 工具和 recipe 變更集中在 `ostree-gpg-sign.bbclass` 與 `wnc-ostree-image.bb` 的正式發行路徑。先用隔離測試 TPM 和 repository 驗證硬體產生的 OpenPGP commit／summary 簽章、雙指紋過渡、可信／未知 signer、缺少簽章及竄改內容。發布前關閉量產設定的開發金鑰 fallback，並以明確的獨立信任流程處理只安裝開發公鑰的裝置。
2. DUT 接入涉及 `qca9075_init_origin.sh`、`qca9075_precheck.sh`、`qca9075_download.sh`、`tr369-firmware.py` 等會存取同一遠端的入口，以及 `meta-wnc/recipes-extended/ostree/ostree_2026.1.bbappend`、KMS 身分／reset 單元與 SELinux policy。各擁有 recipe 安裝各自檔案並宣告套件依賴；更新下載的來源及角色授權由服務端配置。
3. 在隔離測試 remote 上，以 Commissioned 的測試 DUT 在 Enforcing 模式完成真正的雙向握手和完整 OSTree pull。先用 disposable repository 驗收有效憑證、缺少或撤銷的裝置憑證、允許頻道、錯 CA／hostname、redirect、錯簽章、有／無靜態 delta 的下載、下載中斷、輪替、reset fence 與並行負載。檢查 domain、runtime 標籤、AVC 和 audit lost 增量。實作後將腳本和結果放入 `tests/dut/ostree-fota-mtls/`，與提案互連，再進入 BitBake；代表性部署另以核准的測試映像驗收。`tests/dut/ostree-gpg-trust/README.md`

## Side Effects & Caveats

- 嚴格 mTLS 會讓尚未 commissioning 或身分到期的裝置無法使用量產 OTA remote。OTA 伺服器、存量裝置信任、網路與憑證續期需在 rollout 前安排。發行端 TPM clear 或主機更換需要已核准的發行公鑰輪替及復原流程。
- OpenPGP 驗證提供發行者與內容驗證。已被簽署的歷史發行是否允許安裝取決於產品版本政策。此提案使用固定 checksum，保留版本政策的既有決策邊界。
- 此次交付為設計。DUT 已確認相關元件及 SELinux Enforcing 狀態，尚未驗收 OSTree 對 TPM signer 的 engine/provider 握手、硬體 OpenPGP summary 封裝或正式 OTA 伺服器授權。
