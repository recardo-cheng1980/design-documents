# Reset Default：LDAP、SSSD、SSHD、北向 MQTT 與 KMS 清單

盤點日期：2026-12-10。供填入 ConfigurationManager.xlsx 的草稿；原始工作簿未提供至可存取工作區，無法核對或更正其中既有列。以下「建議」尚未經 reset 實測，也不是現有 manifest。以一般 Reset Default 保留設備身分、製造資料及信任為假設；實際範圍須由產品 owner 確認。路徑為 DUT 上的路徑，不含主機工作區路徑。

## 總覽

`Z` 代表 `dmzns`、`itns` 或 `otns`；zone 內路徑 `/<path>` 從 Host 看到的掛載路徑是 `/var/lib/otit/Z/merged/<path>`，可寫 overlay 位於 `/var/lib/otit/Z/delta`。不要刪除整個 delta。停止掛載後 `merged` 不是可靠的存取位置；reset 執行階段需處理 overlay/whiteout 與啟動順序。`zone-extra` 在 zone 啟動時複製，不能假設普通檔案刪除即永久回到 lower layer。

| Service／設定項目 | 使用位置 | 預設位置 | 建議 reset 動作及限制 |
|---|---|---|---|
| Host SSHD 主設定 | `/etc/ssh/sshd_config.host-internal` | `/usr/etc/ssh/sshd_config.host-internal` | 如產品要求恢復主設定，以鏡像版本恢復；保留 owner、mode、SELinux label。重啟前執行 `sshd -t`；確認對應 Host 服務與 socket 設定。 |
| Host SSHD 使用者 tuning | `/var/lib/custom-shell/host-sshd-tuning.conf` | 主設定 `/etc/ssh/sshd_config.host-internal` 的內建設定 | 建議刪除 override 以回到主設定；先協調 `/var/lib/custom-shell/host-sshd-config/` 中 pending 交易，避免 recovery 寫回舊值。刪除後語法與有效值仍須驗證。 |
| DMZ、IT、OT SSHD 主設定 | zone 內 `/etc/ssh/sshd_config`；各 zone `/etc/ssh/sshd_config.d/` | `/usr/share/otit/zone-rootfs-full/etc/ssh/sshd_config`（DMZ、IT）；`/usr/share/otit/zone-rootfs/etc/ssh/sshd_config`（OT）；zone 專屬片段 `/usr/share/otit/zone-extra/Z/etc/ssh/sshd_config.d/` | 主設定和片段由 image／zone 啟動組裝；按明確檔案恢復或重新組裝，不能整目錄刪除，也不要覆蓋執行期產生的信任設定。 |
| DMZ、IT、OT SSHD tuning | zone 內 `/etc/ssh/sshd_config.d/001-dmz-admin-tuning.conf`、`001-it-admin-tuning.conf`、`001-ot-admin-tuning.conf`，分別在對應 zone | zone SSHD 其他設定 | 建議刪除各 zone 自己的 override；先處理 zone `/var/lib/custom-shell/{dmz,it,ot}-admin-config/` 的 pending 交易。刪除後驗證 `sshd -t` 及有效設定。 |
| 四個 plane 的 SSH 認證與信任 | `/var/persist/ssh-trust/planes/{host,dmz,it,ot}/`；相關 `/var/persist/ssh-trust/{host,client,auth_principals}/`、zone 內 `/etc/cert/ssh/`、`/etc/ssh/auth_principals/` 和 `/etc/ssh/sshd-user-ca.conf` | 製造 provisioning，非通用 image 預設 | 一般 reset 保留。plane 專屬的產生檔案由 trust sync／zone 啟動處理；不能宣稱刪掉即可在未 provisioning 的設備重建有效信任。SSH host key、使用者憑證及本地帳號密碼應另列產品政策。 |
| DMZ、IT SSSD／LDAPS 基礎設定 | 各 zone 內 `/etc/sssd/sssd.conf`、`/etc/sssd/conf.d/{dmz,it}-ldap.conf`、`/etc/sssd/ldap-ca.cert` | `/usr/share/otit/zone-rootfs-full/etc/sssd/sssd.conf`；`/usr/share/otit/zone-extra/{dmzns,itns}/etc/sssd/conf.d/{dmz,it}-ldap.conf` 和 `/usr/share/otit/zone-extra/{dmzns,itns}/etc/sssd/ldap-ca.cert` | 按 zone 恢復所需鏡像檔；LDAPS 伺服器、search base、CA 等需配套。保留所有權、權限及 label；不得依賴 SSSD 自動生成缺失的設定。Host 不使用 SSSD；OT 不使用 LDAP/SSSD。 |
| DMZ、IT SSSD 管理員 override | 各 zone 內 `/etc/sssd/conf.d/50-zone-admin.conf` | 同 zone `/etc/sssd/conf.d/{dmz,it}-ldap.conf` | 建議刪除 override，使基礎設定生效；先處理 zone `/var/lib/custom-shell/zone-config/pending`，避免中斷的交易復原舊值。驗證 `sssctl config-check` 和有效 LDAP 連線。 |
| DMZ、IT LDAP mTLS 與動態 bind 設定 | Host `/etc/certs/ldap-dmz/`、`/etc/certs/ldap-it/`；`/run/otit-ldap-{dmz,it}/sssd.conf`，zone 內 `/etc/sssd/conf.d/zz-otit-ldap.conf` 指向 `/etc/otit-ldap/host/sssd.conf` | 執行期由 Vault/KMS 與 LDAP config service 生成，無通用出廠憑證 | 保留 commissioned 身分及 TPM key；`/run` 為暫存，開機後只有在 commissioning、Vault 等依賴就緒時才可重建。不要把動態設定當作持久預設檔或把 LDAP client key 複製到 zone。 |
| OpenLDAP client 設定 | Host `/etc/openldap/ldap.conf` | `/usr/etc/openldap/ldap.conf` | 如納入 reset，從 image 恢復而非刪除；此檔可能被其他 LDAP client 和 KMS 服務共用。 |
| SSSD cache | 各 DMZ、IT zone 內 `/var/lib/sss/` | 無 | 預設建議保留，是否清除 offline credential/cache 待產品決定；若清除，應停用對應 SSSD 並限制至確認的 cache 路徑，不能直接刪整個 zone overlay。 |
| 北向 MQTT endpoint override | `/etc/custom-shell/mqtt-endpoints.json`；交易狀態 `/var/lib/custom-shell/host-mqtt-endpoint-config/` | `/etc/kms-mqtt-trigger/config.json`、`/etc/device-commission/config.json` 的 endpoint 值 | 建議刪除 override 以回到各服務設定；先協調 pending 交易。兩個服務的 operational／provisioning endpoint 是一組設定，需一起核對；恢復 endpoint 可能改變連線目的地。 |
| 北向 MQTT trigger | `/etc/kms-mqtt-trigger/config.json` | `/usr/etc/kms-mqtt-trigger/config.json` | 如納入 reset，從同版本 image 恢復；不要把缺檔視為已驗證可自動重建。 |
| OT→DMZ MQTT bridge／broker | OT zone 的 `mosquitto.service` 與 DMZ zone 的 `otit-dmz-broker.service`；各 zone 執行期 `/run/otit-mqtt-broker/mosquitto.conf` | `/usr/libexec/otit/otit-mqtt-broker-start` 在各 zone 啟動時生成 | 將兩個 broker 和 bridge 納入清單；執行期設定由啟動腳本生成，重開機後重建，不需恢復檔案。實際 bridge 來源為啟動腳本，不能把 `/etc/mosquitto/mosquitto.conf` 視為此 service 的有效設定。 |
| OT MQTT broker logging override | OT zone `/var/lib/custom-shell/ot-mosquitto-logging.conf` | OT zone `/etc/otit/ot-mosquitto-logging.default` | 建議在協調 `/var/lib/custom-shell/zone-config/pending` 與停止寫入後刪除 override；下次 broker 啟動時使用預設檔。 |
| OT／DMZ MQTT broker 憑證及信任 | Host `/etc/certs/ot-mosquitto/`、`/etc/certs/dmz-mosquitto/`；zone 內 `/etc/otit-mqtt/host/`；OT zone `/etc/otit-mqtt/trust/` | KMS／TPM 身分與 Host 執行期 bind mount | 一般 reset 保留憑證、密鑰、信任及 phase；不建議因設定重置而重新發證。舊的 `/var/lib/otit/dmz-bridge/` 亦應依 owner 確認用途後處理，勿逕行刪除。 |
| Device commissioning | `/etc/device-commission/config.json` | `/usr/etc/device-commission/config.json` | 如納入 reset，從同版本 image 恢復；保留 IDevID、commissioning markers 與已簽發憑證，避免不必要重新註冊。 |
| KMS 設定 | `/etc/kms-cert-manager/config.json`、`/etc/kms/kms-openssl.cnf` | `/usr/etc/kms-cert-manager/config.json`、`/usr/etc/kms/kms-openssl.cnf`（目標 image 須確認存在） | 如納入 reset，以同版本 image 恢復，保留權限與 SELinux label；先確認與既有 TPM phase 和憑證相容。 |
| KMS 身分／密鑰／phase | `/etc/.tpm2_pkcs11-bootstrap/`、`/etc/.tpm2_pkcs11-commissioned/`、`/etc/.tpm2_pkcs11`、`/etc/kms-pkcs11-phase/`、`/etc/kms/{secrets,sealed-keys}/`、`/etc/certs/` | 無通用預設；bootstrap 與 commissioned 為不同存儲 | 一般 reset 保留；不要清除 TPM、key、cert、active symlink 或兩個 store。`/etc/.tpm2_pkcs11` 是相容性 symlink，不是第三個 store。 |
| Vault 與 SecretID | `/etc/vault-agent/vault-agent.hcl`、`/etc/tpm-secret-provision/config`、`/etc/custom-shell/vault-endpoint`；`/etc/vault-agent/role-id`、`/etc/vault-agent/.commissioned`、`/etc/vault-agent/.first-certs-issued`；`/run/vault/` | 設定檔分別 `/usr/etc/vault-agent/vault-agent.hcl`、`/usr/etc/tpm-secret-provision/config`（須確認）；endpoint override 缺失時依服務設定 | 如納入 reset，恢復設定檔、刪除 endpoint override 前須協調 pending 交易；保留 RoleID、sealed SecretID、markers。`/run/vault/` 暫存於重開機消失，成功重建取決於有效 commissioning、TPM 和 Vault。不可 seal Vault server。 |
| 製造 IDevID | `/var/persist/idevid/` | 無 | 一般 reset 保留；未製造設備不可憑空重建 IDevID 或 Vault credential。 |

## SSH 登入密碼 reset

SSH 登入密碼與 SSHD 設定是不同項目。各 plane 的本機 User 1 密碼存於該 plane 的 `/etc/shadow`；密碼登入開關則存於該 plane 的 `/etc/security/ssh-user1-password.allow`。四個 plane 的密碼變更狀態分別存於 Host 的 `/etc/credential-monitoring/linux/{host,dmzns,itns,otns}/`。不要刪除或整檔恢復 `shadow`，也不要直接刪除監控狀態目錄。

| Plane | 本機 User 1 帳號 | 從 Host 存取的 shadow 路徑 | 密碼登入政策預設 |
|---|---|---|---|
| Host | `hostadmin`、`auditor` | `/etc/shadow` | `/usr/etc/security/ssh-user1-password.allow` |
| DMZ | `hostadmin`、`auditor`、`otadmin`、`otoperator`、`dmzadmin` | `/var/lib/otit/dmzns/merged/etc/shadow` | `/usr/share/otit/zone-extra/dmzns/etc/security/ssh-user1-password.allow` |
| IT | `itadmin` | `/var/lib/otit/itns/merged/etc/shadow` | `/usr/share/otit/zone-extra/itns/etc/security/ssh-user1-password.allow` |
| OT | `otadmin`、`otoperator` | `/var/lib/otit/otns/merged/etc/shadow` | `/usr/share/otit/zone-extra/otns/etc/security/ssh-user1-password.allow` |

已安裝的 root-only 工具 `/usr/sbin/otit-user1-reset-password reset <host|dmzns|itns|otns> <account>` **逐一**將指定本機帳號恢復至 image 初始密碼 hash，並強制下次密碼登入時變更。成功時輸出 `PASS: <plane> <account> change_required` 並回傳 0；失敗或中斷可能需要檢查帳號狀態及使用其 `recover` 動作。此工具不重設 LDAP 帳號。若設備曾使用獨立 provisioning 密碼，此工具恢復的 image 初始密碼不是該設備的獨立初始密碼，須另以授權方式交付。依本次決定，L2 重設上述全部本機帳號並恢復 Host 密碼登入名單；L1 策略仍待確認。監控狀態由密碼 reset owner 更新，不直接刪除。

工作簿「總覽」第 98 列（由原 113–118 列整併）記錄了密碼、登入政策及監控狀態；「manifest欄位_hook」14–17 列為 `host-user1-password-reset`、`dmz-user1-password-reset`、`it-user1-password-reset`、`ot-user1-password-reset`。這四個 hook **尚未實作**；L2 wrapper 須逐帳號同步呼叫上述工具、確認每次成功，部分失敗須回報非 0，並遵守所有 PRE hooks 共用的 120 秒預算；可行性尚待驗證。

## manifest欄位_hook：建議的 Pre placeholder

以下命令與名稱是待實作契約，**目前不存在，不能登錄為可執行 hook**。Owner 為功能責任範圍，非已確認的個人／團隊。實際是否需要 hook 取決於 reset 執行器能否在停服務、安全處理 pending 與排除並行寫入後完成檔案處理；目前無證據證明其能做到。

| Service | Owner | Hook名稱 | 呼叫類型 | Script command（待實作） | 完成判定 |
|---|---|---|---|---|---|
| Host SSHD | Host SSH | `host-sshd-reset-pre` | SCRIPT | `/usr/libexec/reset/host-sshd-reset-pre` | 阻止新設定交易、等待現有交易結束並安全處理 pending；確認 SSH 設定不會被寫回。全部同步完成才回傳 0；失敗或逾時非 0。後續檔案處理與重啟驗證由 reset coordinator 負責。 |
| Zone SSHD | Zone SSH | `zone-sshd-reset-pre` | SCRIPT | `/usr/libexec/reset/zone-sshd-reset-pre --zone dmz`；`--zone it`；`--zone ot` | 分別協調對應 zone 的 SSH tuning 交易與 pending，阻止 reset 期間重新寫入；待該 zone 安全進入可處理狀態後才回傳 0，失敗或逾時非 0。 |
| DMZ／IT SSSD、LDAP | Zone LDAP/SSSD | `zone-ldap-reset-pre` | SCRIPT | `/usr/libexec/reset/zone-ldap-reset-pre --zone dmz`；`--zone it` | 協調該 zone 的 SSSD 設定交易與 pending，等待 SSSD／相關 writer 停止或確保不可寫回；確認完成後回傳 0。若產品選擇清 cache，須在相同安全條件下按已確認範圍處理並驗證；失敗非 0。 |
| 北向 MQTT | MQTT client | `mqtt-northbound-reset-pre` | SCRIPT | `/usr/libexec/reset/mqtt-northbound-reset-pre` | 協調 endpoint 編輯交易及 pending，停止／隔離會寫回所選設定的服務；等待動作實際結束且檢查狀態後才回傳 0；失敗或逾時非 0。 |
| OT／DMZ MQTT broker | Zone MQTT | `zone-mqtt-reset-pre` | SCRIPT | `/usr/libexec/reset/zone-mqtt-reset-pre` | 若執行器不能安全停止服務及處理交易，此 placeholder 須協調 OT logging 的 pending，阻止新交易，等待 OT `mosquitto.service` 與 DMZ `otit-dmz-broker.service` 停止並確認不會寫回，才回傳 0；逾時或失敗回傳非 0。檔案 reset 與重開機後 bridge 驗證由 coordinator 負責。 |
| KMS／Vault／commissioning | KMS | `kms-config-reset-pre` | SCRIPT | `/usr/libexec/reset/kms-config-reset-pre` | 僅協調列入 reset 的設定及 Vault endpoint pending 交易，停止相關 writer 並確認退出；保留身分與金鑰。所有步驟確認完成才回傳 0；失敗或逾時非 0。 |

執行器必須定義這些 hook 與檔案刪除／恢復、重開機的順序，處理競態、失敗重試及斷電；不能把「已提交非同步工作」當成功。只有 Pre hook 時，重開機後的服務啟動、LDAP 認證、SSH 登入及 MQTT mTLS 需由獨立驗證流程確認，不能由 Pre hook 事先聲稱成功。

現有 `/usr/bin/kms-certctl restore-tpm --confirm ERASE` 啟動非同步 reset worker；目前工作樹的 worker 清除 TPM persistent handles/NV、兩個 store、IDevID 和 SSH trust。它是破壞性製造重置流程，既不適合一般 Reset Default，也不符合上述保留策略，不能直接填為上述 hook。若另有經授權的製造抹除需求，必須另行定義 scope、完成等待與失敗處理。

## Side Effects & Caveats

- 恢復 SSH、LDAP 或 endpoint 預設可能中斷遠端管理或改變連線目標；恢復權限與 SELinux label，重啟前驗證語法、重啟後驗證登入與連線。
- 停止 zone MQTT broker 會暫時中斷 OT 資料與 OT→DMZ forwarding；應在重啟後確認兩端服務、TLS 連線及 `application/#` 端到端傳遞。現有 DMZ listener 設 `require_certificate false`；不要將此 bridge 描述為雙向 TLS client certificate 認證。執行期生成的設定未明確啟用 persistence，retained message／session 的產品 reset 政策仍須確認。
- LDAP cache 清除可能使離線登入不可用；清除密鑰、製造信任或 Vault commissioning 狀態可能造成無法登入、失去 MQTT 或無法重新 commissioning。
- `/etc` 是 OSTree 可寫層；image 預設需從同一部署版本取用。Zone 是各自的 overlay，`zone-extra` 啟動複製及 bind mount 會影響實際位置，不能只用 Host 的 `/usr/etc` 推論 zone 預設。
- DUT 唯讀盤點：三個 zone 均在執行，DMZ、IT 的 SSHD／SSSD active，OT SSHD active、SSSD inactive；Host KMS、MQTT trigger、Vault agent active，但 `tpm-secret-provision.service` failed。SELinux 為 permissive，當次 journal AVC 查詢為 0；不代表 enforcing 已驗證。沒有執行 reset、重啟或修改 DUT。
- 工作樹中的 KMS／commissioning 有尚未提交變更，文件包含目前工作樹證據；部署 image、owner、所有可選預設檔、實際 hook 與完整 reset 行為仍須確認。

參考：[zone 啟動與 overlay](https://T1AMAGLB01.wneweb.com.tw/aiot_gw/uct-iq9075/-/blob/3962692d4b43edd9c0182d9948393ba1830af87e/meta-wnc/recipes-containers/otit-separation/files/zone-hooks.sh)、[zone SSSD 設定交易](https://T1AMAGLB01.wneweb.com.tw/aiot_gw/uct-iq9075/-/blob/3962692d4b43edd9c0182d9948393ba1830af87e/meta-wnc/recipes-containers/otit-separation/files/zone-admin/zone-config.py)、[北向 MQTT endpoint 設定](https://T1AMAGLB01.wneweb.com.tw/aiot_gw/uct-iq9075/-/blob/3962692d4b43edd9c0182d9948393ba1830af87e/meta-wnc/recipes-security/host-endpoint-recovery/files/host-mqtt-endpoint-config.py)、[KMS TPM reset worker](https://T1AMAGLB01.wneweb.com.tw/aiot_gw/uct-iq9075/-/blob/3962692d4b43edd9c0182d9948393ba1830af87e/meta-wnc/recipes-security/kms-cert-manager/files/kms-tpm-reset)、[既有持久化清單](https://T1AMAGLB01.wneweb.com.tw/aiot_gw/uct-iq9075/-/blob/3962692d4b43edd9c0182d9948393ba1830af87e/docs/factory-reset/persistence-inventory-2026-10-23.md)。
