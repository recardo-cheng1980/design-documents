# IQ-9075 OSTree FOTA 發行簽章驗證與分階段下載設計

**狀態**　設計提案 · 2026-12-24

**工程基準**　IQ-9075 QLI 2.0，`3e7f554dcda799ad2883466b398bfea6b58ccd4a`。

FOTA 以 DUT 上核准的 OpenPGP 公鑰環驗證 OSTree commit 與 repository summary。發行方提供 OSTree 相容的簽章及核准的公開金鑰，並自行管理發行私鑰。Bootstrap／Provisioned 使用隨映像交付的預設公鑰包，映像下載採嚴格驗證伺服器的 HTTPS。Commissioned 可透過受管通道更新公鑰包，映像下載使用 DUT TPM 裝置私鑰進行 mTLS。[組態備份簽章與跨階段遷移設計](configuration-backup-signature-design.md)

```mermaid
flowchart LR
    S[發行方] -->|已簽章的 commit 與 summary| R[OTA repository]
    R -->|依裝置階段透過 HTTPS 或 mTLS 下載| D[DUT FOTA]
    T[DUT TPM] -->|Commissioned mTLS 客戶端驗證| D
    P[受信任的發行公鑰] -->|驗證 commit 與 summary| D
```

## 現行 FOTA 與可行性

- Build 已以 GPG 簽署 commit，並在產生靜態 delta 後建立及簽署 summary。生產簽章目前可由設定指定；預設路徑可匯入工程用開發金鑰。DUT 端使用 `/etc/certs/ostree/wnc-ostree.gpg` 作為公鑰環。`meta-wnc/classes/ostree-gpg-sign.bbclass` · `meta-wnc/recipes-fota/wnc-ostree-image/wnc-ostree-image.bb`
- Yocto 已交付 `/etc/fota/fota_config.json`，FOTA worker 從中讀取並執行更新步驟。現行映像 URL 由每筆 FOTA 工作的 `ostree_url` 參數傳入。既有 `--set config` 只接受 `ostree-url` 和 `ssl`，寫入 `/var/lib/fota/config_store.json`。本提案新增公鑰包預檢，以及 Commissioned 專用的 `trust_bundle_transport` 和 HTTPS 模式所需的 `trust_bundle_url`。`meta-wnc/recipes-fota/wnc-fota/wnc-fota_1.0.bb` · `meta-wnc/recipes-fota/wnc-fota/files/fota_manager.py`
- FOTA `qca9075_init_origin.sh` 會先用 `curl -k` 探測 repository 目錄，再寫入 `tls-permissive=true` 的 remote。`qca9075_precheck.sh` 用該 remote 下載 commit metadata，`qca9075_download.sh` 以 `ostree admin upgrade` 下載及準備部署。TR-369 有自己的 manifest 與 remote 建立流程，已支援嚴格 TLS 及固定 commit checksum。新的 mTLS 設定須在實際使用的入口生效。`meta-wnc/recipes-fota/wnc-fota/files/qca9075_init_origin.sh` · `meta-wnc/recipes-fota/wnc-fota/files/qca9075_precheck.sh` · `meta-wnc/recipes-fota/wnc-fota/files/qca9075_download.sh` · `meta-wnc/recipes-fota/wnc-fota/files/tr369-firmware.py`
- DUT 有 OSTree 2026.1（libcurl、GPGME）、curl 8.19.0／OpenSSL 3.5.6、PKCS#11 engine/provider 及 p11-kit client module。`wnc-fota-workers.service` 在 Enforcing 下以 `fwupgrade_t` 運行。OSTree remote 清單為空，DUT 維持 Bootstrap。唯讀查核確認了軟體元件，實際 FOTA 下載及部署驗章仍需獨立驗收。
- OSTree 2026.1 的 curl fetcher 遇到 `pkcs11:` 私鑰 URI 會選擇 `pkcs11` ENGINE 和 `ENG` key type，現有 fetcher 也會自動追隨 redirect。curl 8.19 已有 `PROV` key type。可以先用現有 engine 驗證 PKCS#11 URI 的 mTLS 基本互通性；量產建議採專案已使用的 OpenSSL 3 provider／p11-kit 模式，並加上 FOTA 專屬的 remote 來源限制。[OSTree v2026.1 curl fetcher](https://github.com/ostreedev/ostree/blob/v2026.1/src/libostree/ostree-fetcher-curl.c#L887) · [libcurl 私鑰類型](https://curl.se/libcurl/c/CURLOPT_SSLKEYTYPE.html) · `meta-wnc/recipes-security/rsyslog-tpm-forward/files/rsyslog-forward-openssl.cnf`

## DUT 驗章信任與部署條件

| DUT 設定 | 用途 |
| --- | --- |
| `gpgkeypath` | 讀取核准的發行公鑰環。OSTree／GPGME 使用這些 OpenPGP 公鑰驗證 commit 與 summary。 |
| `tls-ca-path` | 驗證 OTA 伺服器的 TLS 憑證。 |
| `tls-client-cert-path`、`tls-client-key-path` | 在 Commissioned mTLS 入口證明 DUT 裝置身分。私鑰以 TPM 保護，OSTree 以 `pkcs11:` URI 引用。 |

1. **Bootstrap／Provisioned。** `wnc-ostree-keys` 隨量產映像交付 `/etc/certs/ostree/wnc-ostree.gpg`，作為預設公鑰包的公鑰環。隨映像交付的產品設定限制適用產品、頻道和完整金鑰指紋。FOTA 從該固定路徑唯讀載入，檔案由套件和主機存取政策保護。這兩個階段的公鑰管理範圍限於預裝與本機讀取。`meta-wnc/recipes-fota/wnc-ostree-keys/wnc-ostree-keys_1.0.bb`
2. **Commissioned。** DUT 使用預裝的獨立信任管理根公鑰驗證此階段取得的公鑰包。只有信任更新程序可以啟用新世代，FOTA 下載域唯讀存取已核准的公鑰環。
3. 兩個 remote 均啟用 `gpg-verify=true` 和 `gpg-verify-summary=true`。DUT 驗證 `summary` 和 `summary.sig`，依核准頻道選定精確的 commit checksum，再驗證該 commit 的簽章及 OSTree 物件完整性。部署須確認 commit 和 summary 各有至少一個由該階段當前核准金鑰產生的有效簽章。任一物件缺少合格簽章，或物件完整性驗證失敗，即拒絕部署。[OSTree 驗章 API](https://github.com/ostreedev/ostree/blob/v2026.1/src/libostree/ostree-repo.h#L1265)

## Commissioned 公鑰輪替與更新

發行方把簽章金鑰從 A 換成 B 時，須提供 B 的完整 OpenPGP 公鑰及其完整指紋。若 B 是同一主鑰下的新簽章子鑰，DUT 須收到含 B 及有效綁定簽章的更新公鑰。信任主鑰的裝置仍要更新公鑰環，才能驗證 B。若發行方更換主鑰，則一併更新核准的主鑰及簽章金鑰指紋。[OpenPGP 子鑰綁定](https://www.rfc-editor.org/rfc/rfc9580.html#section-5.2.1.8) · [OSTree 驗章結果 API](https://github.com/ostreedev/ostree/blob/v2026.1/src/libostree/ostree-gpg-verify-result.h#L37)

| 例行輪替階段 | 發行端 | DUT 已核准公鑰環 |
| --- | --- | --- |
| A 運行 | 以 A 簽署 commit 及 summary。 | 信任世代 12 含 A。 |
| 預先部署 B | 發布由獨立信任管理根簽署的世代 13 公鑰組合，並以 A、B 各簽一次同一 commit 和 summary。驗證只有 A 與只有 B 的測試公鑰環都可拉取該發行。 | 通過檢查後原子選用世代 13，含 A、B。尚未更新公鑰環的裝置可繼續驗 A。 |
| 結束過渡 | 在約定的裝置覆蓋率與離線支援期限達成後，停止用 A 簽新發行，發布只允許 B 的世代 14。 | 世代 14 的 FOTA 公鑰環只接受 B。 |

1. **授權公鑰更新。** DUT 預先配置獨立的信任管理根公鑰。該根簽署的 manifest 綁定產品、頻道、遞增的 `trust_epoch`、核准與撤銷的完整指紋、OpenPGP 公鑰環的雜湊、有效期間及核准的離線時窗。DUT 獨立驗證 manifest 簽章、世代、資料雜湊、子鑰綁定、用途及有效期，匯入內容限公開金鑰。已上線裝置須先透過既有受信任的發行或受控維護路徑取得此機制及初始信任根。
2. **實際更新 `gpgkeypath`。** DUT 信任更新程序先將公鑰環、manifest 及簽章寫入 `/var/lib/fota/trust/versions/<epoch>/`，同步檔案及目錄後，原子切換 `/var/lib/fota/trust/active`。該指標與選定 manifest 的世代是同一個持久化提交。FOTA 每筆工作把 `gpgkeypath` 指到選定世代的唯讀公鑰環。由 OSTree 驗章結果分別核對 commit、summary 的實際簽章子鑰及主鑰指紋。部署前在短提交租約內確認核准世代及 signer 仍有效。世代有變時對同一 checksum 以新政策重驗，或退出重試。遺失或舊版 manifest 不得降低世代。需要抵抗持久狀態被離線回滾時，實作前另驗證受保護的單調狀態機制及其斷電恢復。[commit 與 summary 驗章 API](https://github.com/ostreedev/ostree/blob/v2026.1/src/libostree/ostree-repo.h#L1265)
3. **處理失陷與停機裝置。** A 確認失陷時跳過例行重疊期，立即發布獨立管理根簽署的撤銷政策。DUT 移除 A 的驗章授權，取消尚未提交且只由 A 授權的下載。只持有 A 的離線裝置重連後先取得最新核准公鑰環，再驗證新發行。無法取得信任更新的裝置走受控維護復原。[OpenPGP 子鑰撤銷](https://www.rfc-editor.org/rfc/rfc9580.html#section-5.2.1.12)

## Commissioned 公鑰包 endpoint 與 FOTA 預檢

Yocto 隨映像提供 `trust_bundle_transport.commissioned`。選用 HTTPS 時另配置 `trust_bundle_url.commissioned`，由 OTA 伺服器或獨立的 Configuration Server 提供唯讀的 `GET /trust/<product>/<channel>/current.json`。公鑰包與映像可共用主機並使用不同路徑。獨立託管時，FOTA 依受保護的來源設定驗證公鑰包端點自己的主機名稱、連接埠與核准 CA，並使用 Commissioned TPM mTLS。此端點只服務採 HTTPS 交付公鑰包的 Commissioned 裝置。

**選用的遠端設定。** 這裡的 Configuration Server 是由裝置管理員操作的授權設定服務。只有需要在執行期調整 Commissioned HTTPS 公鑰包 URL 的部署才新增這項下發機制。`fota_config.json` 同時包含 root worker 的 `modules`、`exec` 和 `args`，由 Yocto 套件管理。選用的設定介面只接受 `trust_bundle_url.commissioned`，建議寫入專用目錄下的 `/var/lib/fota/ota-endpoints/urls.json`。FOTA 讀取有效覆寫，缺少覆寫時採用套件預設值。`meta-wnc/recipes-fota/wnc-fota/files/fota_workers.py` · `meta-wnc/recipes-fota/wnc-fota/files/wnc-fota-workers.service`

### ACS 失陷時的權限邊界

安全設計假設 ACS 可能失陷，且仍能送出通過身分驗證的更新指令。DUT 將工作觸發、端點設定及簽章信任交給不同授權。

| 輸入或權限 | DUT 授權規則 |
| --- | --- |
| ACS／USP 的 FOTA 工作 | 接收更新請求。沿用 `ostree_url` 供既有入口相容檢查。若指令帶 URL，正規化後須符合該階段受管的 release 來源及路徑範圍。FOTA 用本機核准設定解析實際的 release base 和 repository。未核准的 URL 在任何 DNS 查詢、連線或檔案下載前拒絕。 |
| 公鑰包及映像的實際端點 | DUT 根據本機受保護的裝置階段、產品及頻道設定選擇。ACS 工作介面只授權觸發更新，無權寫入傳輸模式、`trust_bundle_url`、KMS Broker 設定、repository 設定、允許清單、TLS CA 或 OpenPGP 信任資料。 |
| 選用的公鑰包 URL 覆寫 | 由獨立於 ACS 的設定管理授權簽署。DUT 預裝對應的驗證信任，專用接收程序驗證設定用途、適用裝置或產品／頻道、遞增的設定世代、欄位及 Commissioned 核准的 HTTPS scheme、主機與連接埠，再原子提交。ACS 帳號和憑證只具備工作觸發權限。允許清單及信任根由受保護的佈建或維護流程管理。無效覆寫保留上一份核准資料。 |
| 公鑰與映像啟用 | 預設公鑰包隨受信任的映像交付。Commissioned 更新公鑰包須經獨立信任管理根驗簽。映像須有該階段目前授權的 OpenPGP 簽章，並符合該頻道的目標 checksum、版本與部署政策。 |

所有入口在使用 `ostree_url` 做可達性探測、解析 release 或建立 mTLS 之前套用上述檢查。工作參數經結構化介面或獨立 argv 參數傳遞，與 shell 指令分開。依該階段固定 HTTPS 來源及允許路徑，拒絕 redirect 和未核准的代理或 mirror。伺服器驗證及客戶端驗證要求由階段政策固定，既有 `--set config ssl` 無權調整。ACS 失陷仍可能觸發核准頻道的更新或重複送出請求。部署前須執行工作准入及產品核准的版本政策。`meta-wnc/recipes-fota/wnc-fota/files/fota_manager.py` · `meta-wnc/recipes-fota/wnc-fota/files/tr369-firmware.py`

### 選用的 KMS MQTT 公鑰包通道

需要在 ACS 失陷或停機時維持獨立的公鑰更新路徑，建議 Commissioned 選用 KMS 北向 MQTT 交付完整簽署公鑰包。ACS 負責觸發工作，KMS 通道交付信任資料，OSTree 透過 `ota` 使用 FOTA 專用 TPM 身分取得映像。獨立管理的 HTTPS 也能隔離 ACS 的權限。由受保護的部署設定選定傳輸。通道不可用時依下節的離線條件處理，切換通道需經受信任的部署設定。

**Broker 設定與權限。** Commissioned `kms-mqtt-trigger` 沿用現有的 LDevID mTLS 連線，從 `/etc/kms-mqtt-trigger/config.json` 取得 operational Broker 及伺服器 CA。既有 Host 管理工具可以透過 `/etc/custom-shell/mqtt-endpoints.json` 覆寫 Broker 主機及連接埠。新增公鑰包通道之前，部署須核准實際的 Broker 主機、連接埠及 CA，並確保管理介面、端點和 CA 的寫入權、Broker 管理帳號及發布 ACL 皆與 ACS 隔離。Broker 將 LDevID 憑證身分綁定裝置 topic 與伺服器端的產品／頻道授權。公鑰包的簽章權由獨立的信任管理端持有。以下 topic 預設拒絕，僅允許表列的發布與訂閱方向。`meta-wnc/recipes-security/kms-mqtt-trigger/files/kms-mqtt-trigger-idevid.service` · `meta-wnc/recipes-security/kms-mqtt-trigger/files/kms-mqtt-trigger.py` · `meta-wnc/recipes-security/host-endpoint-recovery/files/host-mqtt-endpoint-config.py`

| 新增 QoS 1 topic | 發布者 → 訂閱者 | 內容 |
| --- | --- | --- |
| `kms/<device-id>/fota/trust/v1/request` | 對應 DUT → 獨立發布服務 | 唯一的 `request_id`、產品及頻道。發布服務依 Broker 認證的裝置授權選取完整公鑰包。 |
| `kms/<device-id>/fota/trust/v1/reply` | 獨立發布服務 → 對應 DUT | 相同的 `request_id`，明確回報請求已接受或拒絕。接受後交付完整公鑰包，或明確回報服務暫時不可用。所有回覆均禁用 retained。 |
| `kms/<device-id>/fota/trust/v1/result` | 對應 DUT → 獨立發布服務 | DUT 在驗證並確認已啟用公鑰環後回報 `applied` 和 `trust_epoch`，失敗則回報狀態。 |

1. **請求與更新。** 在 FOTA 預檢、連線成功後及受保護設定指定的定期間隔請求公鑰包。定期請求在 ACS 停機且 MQTT 維持連線時仍執行，單獨更新信任資料。每個裝置的同一作用範圍只保留一筆進行中的請求，合併同一生命週期世代的同時請求。等待有效 `SUBACK` 後才送請求。`PUBACK` 確認 MQTT 傳送，應用層回覆才確認發布服務接受請求。現有 trigger 尚未確認 `SUBACK` 並將部分 TLS 錯誤統一回報為 `ConnectionError`。新增介面須明確區分連線、TLS 認證、授權、設定及應用層結果，供 FOTA 套用離線政策。
2. **回覆與啟用。** Trigger 只處理當前連線與生命週期世代內、符合待處理 `request_id` 且未逾時的回覆。拒絕 retained 及未配對的回覆。在解析及轉送前限制訊息大小。透過 Commissioned 專用 Unix socket 將簽署資料交給 Host FOTA 信任更新程序，驗證與提交在 MQTT 接收迴圈之外執行。QoS 1 重送可回報既有結果，快取時間只在新的有效請求成功時更新。`request_id` 用來關聯請求，DUT 依 manifest 的簽章、世代及有效期決定是否接受公鑰包。驗證公鑰包只使用公開資料。

**發布格式。** 公鑰包是單一 JSON 物件，包含 `manifest_b64`、`signature_b64` 和 `keyring_b64`。HTTPS 的 `current.json` 與 KMS MQTT 都可承載同一格式。信任管理端對 manifest 的原始 UTF-8 bytes 產生獨立簽章，manifest 內的 SHA-256 綁定解碼後的公鑰環。Manifest 的任何內容變更，包括延長有效期，都須推進 `trust_epoch`。HTTPS 伺服器先備妥完整檔案，再原子替換 `current.json`，並設定 `Cache-Control: no-store`。傳輸內容限公開金鑰、manifest 與簽章。簽章私鑰及設定寫入權限由各自的管理端保管。

**必跑預檢。** QCA 和 TR-369 的更新入口都須先完成公鑰包預檢。Bootstrap／Provisioned 載入映像預裝的公鑰包。下列取件及啟用步驟適用 Commissioned。現有 `requires` 缺值會跳過步驟並回報成功。預檢使用明確的失敗回傳，缺少所需設定或合格信任時阻止後續 OSTree pull 和部署。`meta-wnc/recipes-fota/wnc-fota/files/fota_workers.py`

1. **選定來源。** Commissioned FOTA 依受管傳輸設定選定公鑰包來源。HTTPS 取件驗證伺服器 CA 和主機名稱，使用同一下載工作選定的 TPM mTLS 身分世代。選用 KMS 時從核准的 KMS MQTT 管理通道取件。DUT 拒絕未授權的來源、redirect 與過大的回應，並限制等候時間。
2. **驗證公鑰包。** Host FOTA 信任更新程序先以映像預裝的獨立信任管理根驗簽，再核對 manifest 的格式、產品、頻道、世代、有效期間、核准指紋及公鑰環雜湊。Manifest 簽章以解碼後的原始 bytes 為準。有效期使用可信的 DUT 時間檢查。同世代且 manifest 與公鑰環內容相同時沿用現行版本。同世代內容不同或世代較舊時拒絕更新。
3. **啟用後才拉取映像。** 更新程序與生命週期、reset 和傳輸設定的寫入端共用排他提交租約。在租約內重查階段、生命週期世代、reset fence、所選傳輸及其設定世代、產品／頻道、請求期限、manifest 有效期與目前生效的 `trust_epoch`。核對通過後原子啟用，並將確切世代的 `gpgkeypath` 回傳 FOTA。`qca9075_precheck.sh` 的首次 OSTree pull 與 TR-369 的 release 預檢共用此流程。取件暫時中斷時依下節判斷能否使用已核准的離線公鑰包。驗證失敗時保留上次核准的公鑰環供後續工作使用。`meta-wnc/recipes-fota/wnc-fota/files/qca9075_precheck.sh` · `meta-wnc/recipes-fota/wnc-fota/files/tr369-firmware.py`

### Commissioned 離線快取與公鑰包端點暫時不可用

| 情況 | FOTA 行為 |
| --- | --- |
| 已確認公鑰包通道暫時不可用 | 核准來源的 DNS 或 TCP 連線逾時、網路不可達、已驗證 HTTPS 伺服器回傳 `502`、`503`、`504`，或 KMS 發布服務經成功認證和訂閱後明確回報暫時不可用。離線政策已核准且映像 repository 仍可使用時，FOTA 可用有效的 Commissioned 快取繼續，並以 TPM mTLS 下載及驗章。 |
| DUT 完全離線，曾在同一 Commissioned 生命週期世代獲准並完整下載映像 | 採用下方本機續行步驟。缺少必要資料時等待恢復連線。 |
| 其他取檔錯誤 | 停止該次更新，保留現有核准的公鑰環。包含 TLS／mTLS 驗證失敗、`401`、`403`、`404`、KMS Broker 或 topic 授權失敗、未取得有效 `SUBACK`、應用層逾時而原因無法確認、未核准的來源或 redirect、格式錯誤或超出大小限制、manifest 驗證失敗、世代倒退和同世代內容不符。 |
| Commissioned 快取缺失、超過期限、簽署者已撤銷，或無法確認可信時間 | 暫停 FOTA，等待取得有效的 Commissioned 公鑰包，或由受控維護入口交付管理根簽署的完整 Commissioned 公鑰包並執行相同驗證。 |

允許離線時，只使用已在 Commissioned 啟用世代的完整公鑰包。DUT 重新核對 manifest 簽章、產品和頻道、有效世代、雜湊及撤銷政策。可使用期限取 manifest 的 `expires_at` 和「該世代最後一次經核准通道完成新請求並驗證公鑰包的時間，加上簽署的 `offline_max_age_seconds`」之中較早者。信任更新程序按世代持久化這個時間。受控維護匯入的 Commissioned 公鑰包在該世代尚無連線驗證紀錄時，以簽署的 `issued_at` 為起算點。讀取快取、重送已處理的回覆及重新匯入皆無法延長時窗。Broker 或發布者可在新的請求中重送仍有效的同世代資料，離線期限仍受簽署的 `expires_at` 約束。缺少離線許可或核准時窗為零時須連線更新。產品信任政策負責設定這兩項時限。KMS Broker 暫時離線與 DUT 本機 FOTA signer 不可用分開判斷。後者會阻止所有需要 Commissioned mTLS 的映像下載。

### 各階段的本機續行

FOTA 只有在先前已完成授權和下載的工作，才可走本機驗章。完成線上下載時，由 FOTA 持久保存工作階段和生命週期世代、產品、頻道、核准來源和 TLS 模式、適用的公鑰環資訊、Commissioned 身分世代、目標 checksum，以及已驗證的 `summary`／`summary.sig`。重啟或續行時確認時間可信，以當前階段核准的本機公鑰環重新驗證留存的 summary、相同 commit 及完整的本機物件。Bootstrap／Provisioned 使用預設公鑰包，Commissioned 核對有效的離線快取及已知撤銷。部署租約內再核對時間、階段、生命週期和當前公鑰環。所有新網路請求仍須通過該階段的連線政策。若階段或生命週期世代已改變、進行 reset，或工作授權已撤回，停止續行。若另行納入實體媒體匯入，`pull-local` 須使用受管 remote，並啟用 commit 和 summary 的顯式簽章驗證。`docs/security-review/SR-02-57-2-authenticity-review-20261222.md`

FOTA 記錄本次採用的公鑰環。Commissioned 另記錄線上取件或離線快取及其世代。Commissioned 恢復連線時，下一次預檢先重新查詢最新公鑰包。Commissioned 裝置要等到恢復連線或受控維護才會收到新撤銷，離線時窗限制這段風險。

### Endpoint 的安全風險

| 風險 | 控制與限制 |
| --- | --- |
| ACS 失陷後同時送出公鑰包及映像 URL | 工作介面只接收授權範圍內的更新請求。DUT 依本機受管端點發出請求，拒絕 ACS 送出的信任覆寫和超出核准來源的映像 URL。 |
| OTA、Configuration Server 或 KMS Broker 被入侵，回傳其他公鑰 | DUT 只接受由預裝管理根簽署、內容雜湊相符且適用於該產品和頻道的公鑰包。伺服器可控制是否回應，公鑰啟用權由管理根的簽章決定。 |
| 重送先前合法的 manifest | 持久化世代阻擋回到裝置已淘汰的版本。簽署的有效期限制裝置尚未見到新世代時的重送窗口。伺服器可能在舊 manifest 仍有效期間隱瞞較新版本，撤銷覆蓋率須以實際裝置更新確認。 |
| 將裝置認證導到其他主機 | 裝置對每個階段限制可用的 HTTPS 來源，驗證 CA 和 hostname，並拒絕 redirect。Commissioned 的 TPM 私鑰由本機 broker 使用。 |
| Endpoint 無法連線或提供不合理的回應 | 使用唯讀靜態檔案、逾時及大小限制。只有明確的暫時性連線或服務錯誤可進入離線續用檢查。 |

## 分階段的 FOTA remote

OTA 服務同時提供兩個可獨立配置的 HTTPS authority。兩者均驗證伺服器憑證，並要求有效的 OpenPGP commit 及 summary 簽章。`tls-permissive=false` 要求驗證伺服器憑證鏈、有效期及 URL hostname。客戶端驗證由 mTLS 入口要求，依裝置憑證及發行頻道執行授權。

| DUT 階段 | Remote | 下載政策 |
| --- | --- | --- |
| Bootstrap／Provisioned | `ota-early` | 僅驗證伺服器的 HTTPS。伺服器只供應經核准可在早期下載的發行，依部署需求限制來源網段。有網路存取權的客戶端可讀取此入口，因此早期入口使用可公開給該網段的內容。 |
| 切換中 | 暫停新工作 | Commissioning 擁有端在同一受保護的生命週期提交點鎖定 mTLS-only 政策。已進入最終部署提交的早期工作可先完成，其他早期工作在最終政策核對時退出，於新 remote 就緒後重試。 |
| Commissioned | `ota` | mTLS 入口，伺服器強制要求裝置客戶端憑證。DUT 只有在階段、憑證和 broker 一致時下載；身分缺失、過期或驗證失敗時回報原因，拒用早期 remote。 |

### DUT 設定範例

OSTree 從 `/etc/ostree/remotes.d/ota.conf` 取得映像來源及本機 `gpgkeypath`。Bootstrap／Provisioned 固定使用預裝公鑰包。Commissioned 從 `/etc/fota/fota_config.json` 選擇公鑰包通道，HTTPS 的 URL 由 FOTA 讀取，MQTT 的 Broker 由 `kms-mqtt-trigger` 讀取。

| DUT 階段 | 第一步，FOTA 取公鑰包 | 第二步，OSTree 下載映像 |
| --- | --- | --- |
| Bootstrap／Provisioned | 讀取預裝的 `/etc/certs/ostree/wnc-ostree.gpg`。 | `[remote "ota-early"]` 的 `url`，使用 server-only HTTPS。 |
| Commissioned，HTTPS 公鑰包 | `trust_bundle_url.commissioned`，使用 FOTA TPM mTLS。 | `[remote "ota"]` 的 `url`，使用 FOTA TPM mTLS。 |
| Commissioned，KMS 公鑰包 | `kms-mqtt-trigger` 的已核准 operational Broker，使用 LDevID mTLS。 | `[remote "ota"]` 的 `url`，使用 FOTA TPM mTLS。 |

**`/etc/fota/fota_config.json` 的獨立 KMS 範例。** 檔案已存在，下列頂層欄位為新增設計，由 Yocto 隨映像提供。部署將 `trust_bundle_transport.commissioned` 設為 `kms-mqtt`，DUT 透過本機 socket 請 operational trigger 依 KMS 設定取件。傳輸中斷依離線政策處理，通道切換須透過受保護的部署設定。

```json
{
  "trust_bundle_transport": {
    "commissioned": "kms-mqtt"
  }
}
```

**`/etc/fota/fota_config.json` 的 Commissioned HTTPS 範例。** 採 HTTPS 交付 Commissioned 公鑰包的部署才設定 `trust_bundle_url.commissioned`。下例由同一個 Commissioned 主機提供 `/trust/…/current.json` 和映像的 `/repo`。

```json
{
  "trust_bundle_transport": {
    "commissioned": "https"
  },
  "trust_bundle_url": {
    "commissioned": "https://ota.example.com/trust/iq-9075-evk/stable/current.json"
  }
}
```

若部署另行啟用 Configuration Server 動態下發，`/var/lib/fota/ota-endpoints/urls.json` 可用同一個 `trust_bundle_url` 物件提供核准的 Commissioned HTTPS URL 覆寫。

**`/etc/ostree/remotes.d/ota.conf`** 的映像下載設定範例。`ota-early` 的 `gpgkeypath` 指向隨映像安裝的預設公鑰環。`ota` 的 `gpgkeypath` 指向本次核准的 Commissioned 公鑰環。OSTree 用該公鑰環驗證從 `url` 下載的 summary 和 commit。

```ini
[remote "ota-early"]
url=https://ota-early.example.com/repo
tls-ca-path=/etc/ostree/certs/early-server-ca.crt
tls-permissive=false
gpg-verify=true
gpgkeypath=/etc/certs/ostree/wnc-ostree.gpg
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

範例的主機名稱、金鑰物件和 Commissioned 世代路徑在部署時由受保護的 FOTA 設定與當前核准的狀態填入。工作固定使用選定的 remote、公鑰環和已驗證的 commit。Commissioned 工作也固定成對的 TLS 憑證和 TPM 金鑰參照。此 INI 使用現有 OSTree 2026.1 的 `ENG` 互通路徑，量產 provider 設定依下方候選實作接入。

1. KMS 在 `/etc/.tpm2_pkcs11-commissioned` 內建立 FOTA 專用 P-256 金鑰，透過限定的 Vault PKI 角色簽發 `clientAuth` 憑證，以核准的 SAN 綁定裝置身分。發行伺服器在 TLS 握手要求並驗證客戶端憑證、有效期及撤銷政策，再依裝置及發行頻道授權 repository 讀取。DUT 驗證設定的 CA 及 hostname。只在 `.commissioned`、commissioned selector、已發布身分與 broker 就緒以及 reset fence 狀態一致時啟用 remote。
2. 憑證、私鑰 URI、信任組合以同一不可變世代發布。URI 和環境只含金鑰參照，PIN 由 KMS 專用 broker 保管。初步互通測試使用現有 `ENG` 分支。量產候選在 `meta-wnc` 的 OSTree bbappend 新增明確的 `tls-client-key-type=PROV` 支援，在該模式下走 libcurl provider 路徑，保留現有檔案金鑰及 engine 選擇。服務專用 OpenSSL 設定只載入本機 p11-kit 遠端模組，將簽章請求交給專用 broker。
3. FOTA 依受保護設定原子產生兩個 remote，取代現有 `curl -k` 探測和 permissive remote 產生方式。下載工作按持久化生命週期選擇 `ota-early` 或 `ota`，待部署的 origin 指向該階段核准的 remote 和 ref。manifest 查詢、`summary`、commit metadata、objects 與 delta 請求都使用本機選定的來源及其 TLS 設定。FOTA fetcher 拒絕 redirect、未核准的 content URL／mirror／代理和跨來源使用憑證。來源、階段必需的憑證、金鑰參照及驗證設定缺失就回報下載失敗。
4. 以已驗證 release 的確切 commit checksum 預檢、下載和部署，避免預檢後再次讀取可變動的最新 ref。若以外層 manifest 決定目標或路徑，須確認其來源、驗證 release 授權，並與已驗證 summary 的目標對應；沿用 TR-369 固定 checksum 的做法。下載完成後由部署程序確認核准 checksum 和現行信任政策，才更新部署。

## 各階段的 FOTA 執行流程

```mermaid
flowchart TD
    A[接收已授權的 FOTA 工作] --> S{核對持久化階段及工作狀態}
    S -->|Bootstrap 或 Provisioned| E[選 ota-early 採 server-only HTTPS]
    S -->|Commissioned| C[選 ota 並確認 TPM mTLS 身分就緒]
    S -->|切換中或狀態不一致| X[暫停或拒絕工作]
    S -->|離線且同生命週期世代已獲准並完整下載| L[以該階段公鑰環重新驗證本機映像]
    E --> H[載入映像預裝的公鑰包]
    H -->|通過| V
    H -->|公鑰包缺失或不符| X
    C --> M{Commissioned 公鑰包傳輸設定}
    M -->|https| J[從 Commissioned mTLS 端點取公鑰包]
    M -->|kms-mqtt| N[從 operational Broker 取公鑰包]
    J --> K[驗證 Commissioned 公鑰包或核對核准的離線快取]
    N --> K
    K -->|通過| V[驗證 summary 並固定目標 commit]
    V --> P[拉取指定 commit 並驗證簽章及物件]
    P --> D{部署前重查階段及信任}
    L -->|驗證通過| D
    L -->|公鑰環失效或物件不完整| X
    D -->|通過| B[準備部署並於重啟後檢查 booted commit]
    K -->|失敗| X
    V -->|驗章失敗或目標不符| X
    P -->|傳輸或驗證失敗| X
    D -->|需重新預檢| X
```

### Bootstrap／Provisioned 的伺服器驗證 HTTPS

1. FOTA 接收經既有入口授權的工作，核對產品、發行頻道與早期生命週期紀錄，再選 `ota-early`。這一步在任何 repository 或 capsule 的網路請求之前執行。指令附帶的 URL 須符合早期入口政策。
2. 唯讀載入隨映像交付的 `/etc/certs/ostree/wnc-ostree.gpg`，核對適用產品、頻道及核准指紋，將本機 `gpgkeypath` 固定到工作。預裝公鑰環缺失、無法讀取或核對失敗時停止預檢。
3. 以 `ota-early` 的核准 CA 與 URL 主機名稱驗證伺服器，再讀取發行 metadata 與 OSTree summary。確認簽章、核准頻道及目標 checksum 後，拉取該 checksum 並驗證 commit 和物件完整性。缺少有效簽章的映像即使下載成功也不得進入部署。
4. 取得部署提交租約後重查早期階段、生命週期世代及此次使用的預裝公鑰環。通過後保存已驗證的 checksum 與 origin、準備部署，並在依既有流程重啟後核對 booted commit。Bootstrap 與 Provisioned 使用同一套早期入口及驗章流程。

### Commissioned 的 TPM mTLS

1. FOTA 核對 `.commissioned`、commissioned selector 及 mTLS-only 政策。新下載工作另核對 KMS 的 FOTA 身分，選 `ota` 並固定客戶端憑證和 TPM key URI 的同一個世代。憑證或本機 FOTA signer 尚未就緒時停止網路下載。已完整下載的工作依本機續行條件判斷。KMS 公鑰包定期請求以 LDevID 獨立運作。
2. 以部署選定的通道取得 Commissioned 公鑰包。HTTPS 模式使用固定的 FOTA TPM 身分向 `trust_bundle_url.commissioned` 取件，並驗證該來源的核准 CA 和 URL 主機名稱。KMS 模式透過已認證的 LDevID MQTT 通道接收。DUT 通過公鑰包預檢後固定本次核准的 `gpgkeypath`。首次進入 Commissioned 且尚無已啟用的 Commissioned 公鑰包時，須先成功驗證並啟用此階段的公鑰包。
3. 發行 metadata、summary、commit 與物件都向 Commissioned 入口取得。以核准公鑰環驗證 summary 和 commit、固定 checksum 並確認下載完整性。TLS 客戶端驗證或公鑰包驗證失敗時，回報失敗並停止該工作。
4. 提交部署前重查 Commissioned 狀態、已核准的映像簽署者及信任世代。若憑證輪替、信任更新或撤銷使工作狀態失效，重新預檢後才可提交同一 checksum。通過後保存部署資料，依既有流程重啟並核對實際啟動的 commit。

### 階段切換、共用入口與重啟續行

- 一般 `qca9075` 工作在 `qca9075_init_origin.sh` 探測來源前先建立階段與信任狀態，供 `qca9075_precheck.sh`、capsule 檢查及下載步驟共用。`qca9075_download.sh` 使用預檢核准的確切 checksum。TR-369 rootfs 與 full 的 release 驗證共用此入口，full 工作保存待處理發行及 checksum，通過既有 capsule 結果檢查後再完成 rootfs 階段。`meta-wnc/recipes-fota/wnc-fota/files/fota_config.json` · `meta-wnc/recipes-fota/wnc-fota/files/tr369-firmware.py`
- Commissioning 提交 mTLS-only 政策時，讓已持有部署提交租約的早期工作完成提交。其餘早期工作在提交前因生命週期已變而停止。重啟或恢復時重新確認階段、允許的入口及適用公鑰環。轉入 Commissioned 後，使用此階段已核准的公鑰包及入口，重新授權與驗證原先固定的 release。只有通過目前政策驗證的 checksum 才能續行。兩種入口可同時服務各自階段的其他 DUT。

## Enforcing 與 TPM 競爭控制

- 從 `fwupgrade_t` 進入專用 FOTA 下載域。該域只讀取批准的 remote、CA、公鑰環與身分參照，並可連 FOTA signer socket。broker 在獨立域執行，只透過 `tpm2-abrmd` 使用 FOTA token，限制讀取／簽章操作和 key ID。SELinux 規則涵蓋程序轉移、socket peer、D-Bus 及傳遞的 FD、必要的 SQLite 鎖檔。WebUI、zones、一般 shell 與部署程序的域均拒絕連線。實體 TPM 與 PIN 由下載域保持隔離。
- 若啟用遠端 URL 設定，將獨立目錄及資料檔標記給專用設定接收域寫入，FOTA 下載域唯讀。套件管理的 FOTA 流程設定使用原有讀取邊界。
- KMS MQTT 信任通道使用專用 SELinux 標籤的雙向 Unix socket，由 FOTA 信任更新域接收 Commissioned operational trigger 的連線。現有各階段 trigger 共用 `kms-ctrl` 帳號及 `kms_mqtt_trigger_t`，提案在啟用此介面時為 operational trigger 使用專用服務入口與 SELinux domain。雙方檢查 peer label、目前的生命週期世代及 reset fence，只有 Commissioned KMS 模式可使用此 socket。信任更新域獨占 Commissioned 公鑰環、啟用指標和離線狀態的寫入權，僅使用公開金鑰驗證資料。FOTA 執行域對預裝公鑰環僅有讀取權。預設公鑰環由映像套件交付。`meta-wnc/dynamic-layers/selinux/recipes-security/refpolicy/files/wnc_local.fc` · `meta-wnc/dynamic-layers/selinux/recipes-security/refpolicy/files/wnc_local.te`
- KMS 是 TPM 與 PKCS#11 持久狀態的單一寫入端。FOTA mTLS signer 與 KMS LDevID 握手在使用同一個 commissioned store 時，共用 KMS 管理的 TPM 操作排程。先以同時一筆簽章驗收，各作業完成後釋放 TPM session，再處理下一筆。FOTA 為整筆下載工作保留同一個 A/B slot 世代租約，直到該工作完成所有可能的握手或確定已取消。LDevID 握手持有自身世代租約至握手結束。建立及回收物件由 KMS 排他執行。網路等待、公鑰包驗證及 HTTP 資料傳輸期間釋放 TPM 操作鎖，世代租約可繼續有效。正常輪替導引新工作及新 LDevID 握手使用新世代，待舊世代租約釋放後回收。撤銷或 TPM reset 先阻止新操作及部署提交，取消相關工作和連線，確認 session 和租約已清理後才清除受影響狀態。

## 實作範圍與驗收

1. DUT 信任實作由 `wnc-ostree-keys` 提供早期預設公鑰環與 Commissioned 信任管理根。用隔離 repository 與合成公鑰驗收早期階段僅依賴預裝的公鑰環及映像端點，缺失及內容不符時在 pull 前停止。用伺服器記錄或封包紀錄確認早期階段沒有公鑰包網路請求。兩階段均驗證 commit／summary、可信／未知 signer、缺少簽章及竄改內容。只安裝工程公鑰的裝置須經核准的信任佈建才可使用量產 remote。
2. 伺服器端配置兩個映像 TLS 入口。選用 Commissioned HTTPS 交付公鑰包時配置唯讀發布端點。選用 KMS MQTT 時修改 `kms-mqtt-trigger` recipe、operational 單元與發布服務，配置 Broker ACL。只有需要動態覆寫 Commissioned HTTPS 公鑰包 URL 的部署才實作 Configuration Server 下發。DUT 接入涉及由 `wnc-fota` 安裝的預設值、`qca9075_init_origin.sh`、`qca9075_precheck.sh`、`qca9075_download.sh`、`tr369-firmware.py`，以及 `meta-wnc/recipes-extended/ostree/ostree_2026.1.bbappend`、KMS 身分／reset 單元與 SELinux policy。各擁有 recipe 安裝各自檔案並宣告套件依賴。
3. 在隔離測試 remote 上，以 Enforcing 模式驗收兩個映像入口同時服務各自的 DUT 階段。以伺服器記錄確認早期請求採 server-only HTTPS、Commissioned 映像及採 HTTPS 的公鑰包請求使用 FOTA TPM mTLS。另驗證公鑰包獨立託管時使用其核准的 CA 及主機名稱，舊 `ssl` 工作設定無法降低 TLS 要求。驗證切換前後和途中重開機、缺少或撤銷的裝置憑證、mTLS 失敗時拒用早期入口、允許頻道、錯 CA／hostname、redirect、錯簽章、有／無靜態 delta 的完整下載，以及在下載或部署前換鑰。Commissioned 信任測試涵蓋 A-only、A+B、B-only、撤銷、斷電恢復、舊或過期 manifest、同世代不同內容、錯誤公鑰環雜湊及未授權的設定來源。Commissioned 公鑰包離線測試涵蓋明確的網路逾時和 `503` 時續用有效快取，TLS 錯誤／`401`／`403`／`404`／簽章失敗時拒絕續用，重啟後時窗不延長，以及逾期、撤銷及時間回撥時拒絕。另驗證同世代完整工作可本機續行，缺件、跨階段或 reset 後返回同名階段的舊工作皆被拒絕。檢查 domain、runtime 標籤、AVC 和 audit lost 增量。實作後將腳本和結果放入 `tests/dut/ostree-fota-mtls/`，與提案互連，再進入 BitBake。代表性部署另以核准的測試映像驗收。`tests/dut/ostree-gpg-trust/README.md`
4. 在 QCA 和 TR-369 入口測試缺少有效設定或信任時，預檢會拒絕而且沒有後續 pull 或部署。模擬經合法 ACS 身分送出工作，但同時夾帶其他來源的 `ostree_url` 和 `trust_bundle_url`。核對 DUT 拒絕並且未發生未授權的 DNS、連線、TPM mTLS 簽章或信任狀態變更。測試已核准的 URL 仍可啟動工作。若啟用遠端覆寫，再驗證 ACS 帳號、錯誤簽章、舊設定世代、未知欄位如 `modules`／`exec`／`args`，以及超出允許清單的 HTTPS 來源均遭拒絕，並確認有效資料只能由設定接收域寫入。
5. 若採用 KMS MQTT，驗收 ACS 帳號無法修改傳輸模式、Broker、CA 或 Host 端點覆寫，也無法發布或訂閱受限 topic。驗證 Broker 拒絕跨裝置與早期身分存取，並拒絕 DUT 發布到自己的 `reply` topic。關閉 ACS 並保持 MQTT 連線，確認 DUT 定期取件並啟用撤銷，且該更新不觸發 FOTA。測試失敗的 `SUBACK`、只有 `PUBACK`、應用層拒絕、原因未明的逾時、明確暫時不可用、retained、過期或未配對回覆、同一請求重送，以及取件期間改變階段、傳輸設定或執行 reset，確認舊回覆無法啟用或延長離線時窗。核對 Broker 使用 LDevID，`ota` 使用 FOTA 專用 TPM 身分。讓正常輪替發生於同一下載工作的兩次握手之間，確認該工作沿用舊世代，新工作使用新世代。另在 MQTT 重連、FOTA 握手、輪替和 reset 重疊時檢查 session、租約、SELinux AVC 與 Enforcing 下的拒絕案例。

主機用 GnuPG 2.4.4、合成 RSA 主鑰和兩把子鑰驗證 6 個公鑰環案例。A-only 只接受 A，重疊公鑰環接受 A、B，B-only 只接受 B。所有成功案例回報同一主鑰指紋和對應的簽章子鑰指紋。OSTree 雙簽章、信任更新及撤銷後的部署拒絕留待目標測試。

## Side Effects & Caveats

- OTA 服務須同時維護兩個映像 TLS 入口及各自的存取政策。早期入口供應的 commit 與 summary 須有預裝公鑰可驗證的簽章。Commissioned 裝置身分到期時暫停需連線的 OTA，直至憑證復原。Commissioned 使用的發行金鑰輪替須在支援的離線時窗內提供可驗證的過渡路徑，並在 rollout 前部署獨立的信任管理根。
- 選用 KMS MQTT 需增加發布服務、Broker ACL 和 DUT 信任更新介面。定期取件會增加 operational Broker 流量，部署須設定輪詢週期、等候上限及訊息大小，並依撤銷時限驗收。
- FOTA 預檢需要可信的裝置時間。Commissioned 公鑰包離線續用只在核准期間有效，期間可能還未收到最新撤銷。管理根一旦失陷，須透過獨立的受控維護流程恢復信任。
- 已簽署的歷史發行是否允許安裝取決於產品版本政策。若產品禁止降版，須設定最低允許版本，並以有效簽章的舊版映像驗收 QCA 和 TR-369 均拒絕部署。
- 此次交付為設計。DUT 已確認相關元件及 SELinux Enforcing 狀態，尚未驗收新公鑰環的 OSTree commit／summary 驗章、Commissioned TPM mTLS 握手、KMS 公鑰包交付或正式 OTA 伺服器授權。
