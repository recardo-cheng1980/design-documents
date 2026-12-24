# IQ-9075 OSTree FOTA 的 TPM 發行簽章與 mTLS 下載設計

**狀態**　設計提案 · 2026-12-24

**工程基準**　IQ-9075 QLI 2.0，`3e7f554dcda799ad2883466b398bfea6b58ccd4a`。

FOTA 採用分階段的 OSTree remote。Bootstrap／Provisioned 使用嚴格驗證伺服器的 HTTPS，Commissioned 使用 DUT TPM 裝置私鑰進行 mTLS。發行端的 TPM 簽章子鑰簽署 OSTree commit 與 repository summary，DUT 以受信任的 OpenPGP 公鑰驗證兩種下載路徑的內容。發行者授權、裝置下載授權與組態備份簽章各使用自己的金鑰及信任資料。[組態備份簽章與跨階段遷移設計](configuration-backup-signature-design.md)

```mermaid
flowchart LR
    S[發行主機 TPM] -->|簽署 commit 與 summary| R[OTA repository]
    R -->|依裝置階段透過 HTTPS 或 mTLS 下載| D[DUT FOTA]
    T[DUT TPM] -->|TLS CertificateVerify| D
    P[受信任的發行公鑰] -->|驗證 commit 與 summary| D
```

## 現行 FOTA 與可行性

- Build 已以 GPG 簽署 commit，並在產生靜態 delta 後建立及簽署 summary。生產簽章目前可由設定指定；預設路徑可匯入工程用開發金鑰。DUT 端使用 `/etc/certs/ostree/wnc-ostree.gpg` 作為公鑰環。`meta-wnc/classes/ostree-gpg-sign.bbclass` · `meta-wnc/recipes-fota/wnc-ostree-image/wnc-ostree-image.bb`
- FOTA `qca9075_init_origin.sh` 會先用 `curl -k` 探測 repository 目錄，再寫入 `tls-permissive=true` 的 remote。`qca9075_precheck.sh` 用該 remote 下載 commit metadata，`qca9075_download.sh` 以 `ostree admin upgrade` 下載及準備部署。TR-369 有自己的 manifest 與 remote 建立流程，已支援嚴格 TLS 及固定 commit checksum。新的 mTLS 設定須在實際使用的入口生效。`meta-wnc/recipes-fota/wnc-fota/files/qca9075_init_origin.sh` · `meta-wnc/recipes-fota/wnc-fota/files/qca9075_precheck.sh` · `meta-wnc/recipes-fota/wnc-fota/files/qca9075_download.sh` · `meta-wnc/recipes-fota/wnc-fota/files/tr369-firmware.py`
- DUT 有 OSTree 2026.1（libcurl、GPGME）、curl 8.19.0／OpenSSL 3.5.6、PKCS#11 engine/provider 及 p11-kit client module。`wnc-fota-workers.service` 在 Enforcing 下以 `fwupgrade_t` 運行。OSTree remote 清單為空，DUT 維持 Bootstrap。這次唯讀檢查確認軟體元件，實際下載與硬體簽章仍需獨立驗收。
- OSTree 2026.1 的 curl fetcher 遇到 `pkcs11:` 私鑰 URI 會選擇 `pkcs11` ENGINE 和 `ENG` key type，現有 fetcher 也會自動追隨 redirect。curl 8.19 已有 `PROV` key type。可以先用現有 engine 驗證 PKCS#11 URI 的 mTLS 基本互通性；量產建議採專案已使用的 OpenSSL 3 provider／p11-kit 模式，並加上 FOTA 專屬的 remote 來源限制。[OSTree v2026.1 curl fetcher](https://github.com/ostreedev/ostree/blob/v2026.1/src/libostree/ostree-fetcher-curl.c#L887) · [libcurl 私鑰類型](https://curl.se/libcurl/c/CURLOPT_SSLKEYTYPE.html) · `meta-wnc/recipes-security/rsyslog-tpm-forward/files/rsyslog-forward-openssl.cnf`

## 發行端以 TPM 產生 OpenPGP 簽章

1. 由專用發行簽章主機生成 TPM P-256 發行簽章子鑰，驗證金鑰物件屬性及持有證明，由離線 OpenPGP 認證主鑰綁定子鑰。CI 提交已核准的 release 作業到簽章主機，簽章程式只接受指定產品、分支及發行流程的 commit 和 summary。對待簽物件、發行 ID、核准者、指紋與結果留下稽核紀錄。GnuPG `keytotpm` 轉換的是已存在的軟體秘密金鑰，原始 TPM 子鑰由硬體直接生成。[GnuPG `keytotpm` 說明](https://www.gnupg.org/documentation/manuals/gnupg/OpenPGP-Key-Management.html)
2. 簽章主機以支援外部簽章的 OpenPGP 元件對 OSTree 實際使用的 commit 序列化 bytes 及最終 `summary` bytes 建構標準 OpenPGP detached signature。TPM 只執行 ECDSA 簽署，主機負責 OpenPGP 封包與 OSTree 封裝。commit 可用 `ostree_repo_append_gpg_signature()` 加入 `commitmeta`。`summary.sig` 使用 normal-form GVariant `a{sv}`，其中 `ostree.gpgsigs` 為 `aay` 的簽章清單。先驗證封裝與 OSTree 2026.1 互通。所有簽章在 commit metadata 封存、影像交付或遠端發行之前完成。先驗證新 repository 的 commit 及 summary，再原子發布完整版本。[OSTree GPG 簽章 API](https://github.com/ostreedev/ostree/blob/v2026.1/src/libostree/ostree-repo.h#L1243) · [summary 簽章封裝](https://github.com/ostreedev/ostree/blob/v2026.1/src/libostree/ostree-repo.c#L5316) · [OpenPGP 簽章格式](https://www.rfc-editor.org/rfc/rfc9580.html#section-5.2.4)
3. DUT 使用 `gpg-verify=true` 及受保護的 `gpgkeypath`。啟用 `gpg-verify-summary=true` 前，先確認發行與快取路徑會同步提供有效 `summary` 和 `summary.sig`。量產發布必須要求指定的發行 signer，遇到硬體或簽章錯誤就停止發布。TPM 的原始 ECDSA 簽章透過 OpenPGP 封裝交由 OSTree GPG 驗證流程處理。

## 發行子鑰輪替與 DUT 公鑰更新

建議例行輪替發行簽章子鑰，由離線認證主鑰維持穩定的主鑰指紋。發行端以 TPM 生成新子鑰 B，離線主鑰簽署它的子鑰綁定，新子鑰也簽署 OpenPGP 要求的反向綁定。DUT 即使已信任主鑰，也需要收到含 B 與其綁定簽章的完整更新版 OpenPGP 公鑰；只有 A 的舊公鑰環無法驗證 B 的發行簽章。記錄主鑰及實際簽章子鑰的完整指紋。[OpenPGP 子鑰綁定及撤銷](https://www.rfc-editor.org/rfc/rfc9580.html#section-5.2.1.8) · [OSTree 驗章結果 API](https://github.com/ostreedev/ostree/blob/v2026.1/src/libostree/ostree-gpg-verify-result.h#L37)

| 例行輪替階段 | 發行端 | DUT 已核准公鑰環 |
| --- | --- | --- |
| A 運行 | 以 A 簽署 commit 及 summary。 | 信任世代 12 含 A。 |
| 預先部署 B | 發布由獨立信任管理根簽署的世代 13 公鑰組合，並以 A、B 各簽一次同一 commit 和 summary。驗證只有 A 與只有 B 的測試公鑰環都可拉取該發行。 | 通過檢查後原子選用世代 13，含 A、B。尚未更新公鑰環的裝置可繼續驗 A。 |
| 結束過渡 | 在約定的裝置覆蓋率與離線支援期限達成後，停止用 A 簽新發行，發布只允許 B 的世代 14。 | 世代 14 的 FOTA 公鑰環保留 B。舊私鑰停用，歷史簽章紀錄可供獨立稽核。 |

1. **授權公鑰更新。** DUT 預先配置獨立的信任管理根公鑰。該根簽署的 manifest 綁定產品、頻道、遞增的 `trust_epoch`、核准與撤銷的完整指紋，以及 OpenPGP 公鑰環的雜湊。DUT 獨立驗證 manifest 簽章、世代、資料雜湊、子鑰綁定、用途及有效期，匯入內容限公開金鑰。信任更新可從階段允許的 HTTPS 入口取得，授權依據是 manifest 簽章。已上線裝置須先透過既有受信任的發行或受控維護路徑取得此機制及初始信任根。
2. **實際更新 `gpgkeypath`。** DUT 信任更新程序先將公鑰環與 manifest 寫入 `/var/lib/fota/trust/versions/<epoch>/`，同步檔案及目錄後，原子切換 `/var/lib/fota/trust/active`。該指標與選定 manifest 的世代是同一個持久化提交。FOTA 每筆工作把 `gpgkeypath` 指到選定世代的唯讀公鑰環。由 OSTree 驗章結果分別核對 commit、summary 的實際簽章子鑰及主鑰指紋。部署前在短提交租約內確認核准世代及 signer 仍有效。世代有變時對同一 checksum 以新政策重驗，或退出重試。遺失或舊版 manifest 不得降低世代。需要抵抗持久狀態被離線回滾時，實作前另驗證受保護的單調狀態機制及其斷電恢復。[commit 與 summary 驗章 API](https://github.com/ostreedev/ostree/blob/v2026.1/src/libostree/ostree-repo.h#L1265)
3. **處理失陷與停機裝置。** A 確認失陷時跳過例行重疊期，立即發布主鑰簽發的撤銷與獨立管理根簽署的禁止政策，取消尚未提交、只由 A 授權的下載。只持有 A 的離線裝置重連後先取得最新核准公鑰環，再驗證新發行。無法取得信任更新的裝置走受控維護復原。若認證主鑰本身需更換，由獨立管理根簽署新主鑰的完整指紋及子鑰許可，依計畫重疊或於失陷時立即移除舊主鑰。[OpenPGP 子鑰撤銷](https://www.rfc-editor.org/rfc/rfc9580.html#section-5.2.1.12)

## 分階段的 FOTA remote

OTA 服務同時提供兩個可獨立配置的 HTTPS authority。兩者均驗證伺服器憑證，並要求有效的 OpenPGP commit 及 summary 簽章。`tls-permissive=false` 要求驗證伺服器憑證鏈、有效期及 URL hostname。客戶端驗證由 mTLS 入口要求，依裝置憑證及發行頻道執行授權。

| DUT 階段 | Remote | 下載政策 |
| --- | --- | --- |
| Bootstrap／Provisioned | `ota-early` | 僅驗證伺服器的 HTTPS。伺服器只供應經核准可在早期下載的發行，依部署需求限制來源網段。有網路存取權的客戶端可讀取此入口，因此早期入口使用可公開給該網段的內容。 |
| 切換中 | 暫停新工作 | Commissioning 擁有端在同一受保護的生命週期提交點鎖定 mTLS-only 政策。已進入最終部署提交的早期工作可先完成，其他早期工作在最終政策核對時退出，於新 remote 就緒後重試。 |
| Commissioned | `ota` | mTLS 入口，伺服器強制要求裝置客戶端憑證。DUT 只有在階段、憑證和 broker 一致時下載；身分缺失、過期或驗證失敗時回報原因，拒用早期 remote。 |

範例的兩個 authority、金鑰物件及世代路徑由受保護的 FOTA 設定填入。工作啟動時固定 remote、信任世代及已驗證的目標 commit。專用 mTLS 入口在 TLS 握手時即可拒絕缺少裝置憑證的客戶端，同時讓其他早期裝置繼續使用另一個入口。

```ini
[remote "ota-early"]
url=https://ota-early.example.com/repo
tls-ca-path=/etc/ostree/certs/early-server-ca.crt
tls-permissive=false
gpg-verify=true
gpgkeypath=/var/lib/fota/trust/versions/13/wnc-ostree.gpg
gpg-verify-summary=true

[remote "ota"]
url=https://ota.example.com/repo
tls-client-cert-path=/run/fota/identities/generation-42/client-chain.pem
tls-client-key-path=pkcs11:token=kms-commissioned-fota;object=fota-client-a;type=private
tls-ca-path=/etc/ostree/certs/server-ca.crt
tls-permissive=false
gpg-verify=true
gpgkeypath=/var/lib/fota/trust/versions/13/wnc-ostree.gpg
gpg-verify-summary=true
```

1. KMS 在 `/etc/.tpm2_pkcs11-commissioned` 內建立 FOTA 專用 P-256 金鑰，透過限定的 Vault PKI 角色簽發 `clientAuth` 憑證，以核准的 SAN 綁定裝置身分。發行伺服器在 TLS 握手要求並驗證客戶端憑證、有效期及撤銷政策，再依裝置及發行頻道授權 repository 讀取。DUT 驗證設定的 CA 及 hostname。只在 `.commissioned`、commissioned selector、已發布身分與 broker 就緒以及 reset fence 狀態一致時啟用 remote。
2. 憑證、私鑰 URI、信任組合以同一不可變世代發布。URI 和環境只含金鑰參照，PIN 由 KMS 專用 broker 保管。初步互通測試使用現有 `ENG` 分支。量產候選在 `meta-wnc` 的 OSTree bbappend 新增明確的 `tls-client-key-type=PROV` 支援，在該模式下走 libcurl provider 路徑，保留現有檔案金鑰及 engine 選擇。服務專用 OpenSSL 設定只載入本機 p11-kit 遠端模組，將簽章請求交給專用 broker。
3. FOTA 依受保護設定原子產生兩個 remote，取代現有 `curl -k` 探測和 permissive remote 產生方式。下載工作按持久化生命週期選擇 `ota-early` 或 `ota`，待部署的 origin 指向該階段核准的 remote 和 ref。manifest 查詢、`summary`、commit metadata、objects 與 delta 請求都使用所選來源及其 TLS 設定。FOTA fetcher 拒絕 redirect、未核准的 content URL／mirror／代理和跨來源使用憑證。來源、階段必需的憑證、金鑰參照及驗證設定缺失就回報下載失敗。ACS／USP 提供的 URL 須符合該階段的來源政策。
4. 以已驗證 release 的確切 commit checksum 預檢、下載和部署，避免預檢後再次讀取可變動的最新 ref。若以外層 manifest 決定目標或路徑，須確認其來源、驗證 release 授權，並與已驗證 summary 的目標對應；沿用 TR-369 固定 checksum 的做法。下載完成後由部署程序確認核准 checksum 和現行信任政策，才更新部署。

## Enforcing 與 TPM 競爭控制

- 從 `fwupgrade_t` 進入專用 FOTA 下載域。該域只讀取批准的 remote、CA、公鑰環與身分參照，並可連 FOTA signer socket。broker 在獨立域執行，只透過 `tpm2-abrmd` 使用 FOTA token，限制讀取／簽章操作和 key ID。SELinux 規則涵蓋程序轉移、socket peer、D-Bus 及傳遞的 FD、必要的 SQLite 鎖檔。WebUI、zones、一般 shell 與部署程序的域均拒絕連線。實體 TPM 與 PIN 由下載域保持隔離。
- KMS 是 TPM 與 PKCS#11 持久狀態的單一寫入端。每個下載工作固定一致的憑證／金鑰世代，A/B slot 租約防止使用中的私鑰被回收。先沿用 TR-369 的 `--max-outstanding-fetcher-requests=1` 測試，broker 限制同時一筆 TPM 簽章，釋放 session 後再接下一筆。HTTP 資料傳輸不持有 TPM 操作鎖。正常輪替把新工作導到新世代；撤銷或 TPM reset 則停止工作及 broker，確認 session 和 lease 已清理才清除狀態。

## 實作範圍與驗收

1. Release 工具和 recipe 變更集中在 `ostree-gpg-sign.bbclass` 與 `wnc-ostree-image.bb` 的正式發行路徑。先用隔離測試 TPM 和 repository 驗證硬體產生的 OpenPGP commit／summary 簽章、雙指紋過渡、可信／未知 signer、缺少簽章及竄改內容。發布前關閉量產設定的開發金鑰 fallback，並以明確的獨立信任流程處理只安裝開發公鑰的裝置。
2. DUT 接入涉及 `qca9075_init_origin.sh`、`qca9075_precheck.sh`、`qca9075_download.sh`、`tr369-firmware.py` 等會存取同一遠端的入口，以及 `meta-wnc/recipes-extended/ostree/ostree_2026.1.bbappend`、KMS 身分／reset 單元與 SELinux policy。各擁有 recipe 安裝各自檔案並宣告套件依賴；更新下載的來源及角色授權由服務端配置。
3. 在隔離測試 remote 上，以 Enforcing 模式驗收兩個入口同時可服務各自的 DUT 階段。驗證切換前後和途中重開機、缺少或撤銷的裝置憑證、mTLS 失敗時拒用早期入口、允許頻道、錯 CA／hostname、redirect、錯簽章、有／無靜態 delta 的完整下載，以及在下載或部署前換鑰。信任測試涵蓋 A-only、A+B、B-only、撤銷、斷電恢復與舊 manifest 重送。檢查 domain、runtime 標籤、AVC 和 audit lost 增量。實作後將腳本和結果放入 `tests/dut/ostree-fota-mtls/`，與提案互連，再進入 BitBake。代表性部署另以核准的測試映像驗收。`tests/dut/ostree-gpg-trust/README.md`

主機用 GnuPG 2.4.4、合成 RSA 主鑰和兩把子鑰驗證 6 個公鑰環案例。A-only 只接受 A，重疊公鑰環接受 A、B，B-only 只接受 B。所有成功案例回報同一主鑰指紋和對應的簽章子鑰指紋。TPM P-256 綁定及 OSTree 雙簽章拉取留待目標測試。

## Side Effects & Caveats

- OTA 服務須同時維護兩個 TLS 入口及各自的存取政策。Commissioned 裝置身分到期時暫停 OTA，直至憑證復原。發行端輪替須在支援的離線時窗內提供可驗證的過渡路徑，並在 rollout 前部署獨立的信任管理根。
- OpenPGP 驗證提供發行者與內容驗證。已被簽署的歷史發行是否允許安裝取決於產品版本政策。此提案使用固定 checksum，保留版本政策的既有決策邊界。
- 此次交付為設計。DUT 已確認相關元件及 SELinux Enforcing 狀態，尚未驗收 OSTree 對 TPM signer 的 engine/provider 握手、硬體 OpenPGP summary 封裝或正式 OTA 伺服器授權。
