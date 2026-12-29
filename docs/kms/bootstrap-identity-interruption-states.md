# Bootstrap 身分：中斷、等待與停止條件

更新日期：2026-12-29。本文描述**開發中候選方案**，不是已部署產品的功能聲明。
Factory IDevID 不在本次範圍；不得清除 TPM 或以 bootstrap 身分替代 factory／commissioned 身分。

## 共通原則

狀態是最後一次持久保存的檢查點，不代表 TPM 現況一定相同。重開後仍須驗證狀態檔、
token、key 物件及憑證。一般的 key 產生中斷可能留下 0、1 或 2 個物件：0 個可在
授權且未發布的建立階段重試；1 個經驗證屬於該次未發布的建立時可清理再重試；2 個
完整且可用時沿用。非預期狀態保留資料並停止，不自動清除其他身分。

`legacy-untracked` 表示舊身分沒有新狀態紀錄；`state-invalid` 表示紀錄無法驗證。
它們不是「已完成」的證明。短暫 TPM、磁碟或資源不可用時，可在問題排除後重試；
資料損壞、已發布身分遺失或狀態矛盾需要調查。

下列「停止」指該次操作失敗並保留現有資料；是否及何時再次呼叫，取決於服務或
操作流程，不能從階段名稱推定系統一定會自動重試。重開可能發生在操作與寫入下一個
檢查點之間，所以同一個階段可能對應不同 TPM 現況；是否可復原必須重新檢查。

## 每個身分與狀態範圍

| 項目 | 類型與 token | 適用狀態表 |
| --- | --- | --- |
| Bootstrap store／預設 `kms` token | 共用儲存與初始化依賴，本身不是服務憑證 | Bootstrap store 表 |
| Host Mosquitto | Host MQTT broker；使用共用 `kms` token | MQTT 身分表；新建時從 `prepared` 開始，另有 Host 退役狀態 |
| OT Mosquitto | OT MQTT broker；`ot-bootstrap` token | MQTT 身分表 |
| DMZ Mosquitto | DMZ MQTT broker；`dmz-bootstrap` token | MQTT 身分表 |
| MQTT client | DUT 的 `kms-mqtt-trigger` client；`mqtt-bootstrap` token | MQTT 身分表 |
| TR-069 client | 獨立 token，以 CSR 向外部申請憑證 | TR-069 表 |

四個 MQTT 身分共用同一套階段與停止條件，但各自記錄與驗證；一個身分停住不表示
其他身分的 key 損壞。其共用 store 若停住，則可能阻礙多個身分。

## Bootstrap store 的 `kms` token

這是 bootstrap store 的預設 token，Host Mosquitto 使用它；OT、DMZ、MQTT client 及
TR-069 的獨立 token 使用同一個 bootstrap store。store 初始化失敗可能阻礙這些身分。

| 狀態 | 可能停止或等待的條件 | 恢復行為 |
| --- | --- | --- |
| `not-started`／`legacy-untracked` | 尚未開始；或舊 store 沒有新紀錄。舊 store 有殘留但預設 token 無法驗證時停止。 | 已存在且可驗證的 token 沿用，記錄 `ready` 與 `origin=legacy`；無法證明安全的舊狀態不自動清除。 |
| `primary-pending` | TPM primary 無法建立、存取；既有 primary 不被允許，或其識別資料與紀錄不符。 | 在已記錄且可確認的首次初始化中，繼續建立或驗證 primary。 |
| `store-pending` | 資料庫損壞、schema 不完整、primary 資料不符，或有預期外的 token／物件。 | 經檢查的空 store 或已完成初始化的 store 可以繼續。 |
| `token-pending` | token 存取或驗證失敗；有已封存但無法驗證的資料、其他 token 或 key，或資料庫不一致。 | 只有能確認是該次未使用的部分 token，且沒有 seal 或 key 物件時，才清理該 token 後重試。 |
| `ready` | primary 或 token 指紋改變，或 token 無法驗證。 | 停止並保留狀態；不自動重建。 |
| `state-invalid` | 狀態檔無法讀取、格式／內容不符，或擁有者、權限、檔案類型不安全。 | 保留資料並調查；不能把此狀態當作首次建立。 |

## Host Mosquitto、OT Mosquitto、DMZ Mosquitto、MQTT client

Host Mosquitto 使用預設 `kms` token。其他三者各有獨立 token：`ot-bootstrap`、
`dmz-bootstrap`、`mqtt-bootstrap`。最後一項是 DUT 上 `kms-mqtt-trigger` 的 client
身分。Host 的復原必須只操作其 label 對應的物件。

| 狀態 | 可能停止或等待的條件 | 恢復行為 |
| --- | --- | --- |
| `not-started`／`legacy-untracked` | 尚未開始；或舊身分沒有狀態紀錄。已存在但不完整的舊身分可能無法安全判定。 | 完整且可驗證的舊身分沿用並記錄 `origin=legacy`。舊 URI-only 身分僅在 bootstrap 階段、token 可驗證且**整個 token 無物件**、兩個憑證檔都不存在時，依使用者授權建立新 key；既有信任可能失效。 |
| `token-pending`（OT／DMZ／MQTT client） | token 無法建立或驗證；殘留 token 狀態不明。 | token 尚未建立時繼續初始化；若可證明僅有未封存、無物件的部分 token，清理該 token 後重試，其他無法驗證狀態則停止。Host 使用既有共用 token，不以此階段建立新 token。 |
| `prepared`／`legacy-recovery` | token 指紋或 URI 不符、物件重複／不符合預期、或未提交 key 時已出現憑證。 | 0 個物件時建立 key pair；2 個完整且可用的物件時沿用；1 個可確認且未發布的物件進入清理。`legacy-recovery` 保留舊 URI 來源。 |
| `partial-cleanup` | 部分物件無法確認、刪除失敗，或清理後仍有不預期物件。 | 只刪除已確認的該身分部分物件；確認清空後重試。再次中斷可從清理檢查點繼續。 |
| `key-committed` | 已確認的 key 遺失、不完整、不可用或 token 改變。 | 停止；不建立替代 key。 |
| `certificate-pending` | 憑證產生、保存或驗證失敗，或憑證與 key 不符。 | 保持原 key，繼續驗證與發布；不重新產生 key。 |
| `ready` | key、token 或憑證驗證失敗。 | 停止使用並保留狀態；不自動更換 key。 |
| `retirement-pending`／`retired`（Host） | 切換至 commissioned 身分後，舊 bootstrap 的移除尚未完成或已完成。 | 繼續既有退役流程；不重新建立 Host bootstrap key。 |
| `state-invalid` | 身分狀態檔無法讀取、格式／內容不符，或檔案類型、擁有者、權限不安全。 | 停止並保留資料；不可依未知狀態產生或刪除 key。 |
| `configuration-invalid` | 缺少該身分查詢所需的 bootstrap 目錄或 token 設定。 | 修正設定後再查詢；不表示 token 或 key 的健康狀態。 |

Host Mosquitto 共用 token；對舊 URI-only 的例外不會因「找不到 Host label」而忽略
其他服務物件。`origin=legacy` 可在完成後保留舊狀態復原的來源。

## TR-069 client

TR-069 使用獨立 token 與 CSR／憑證簽發流程。等待外部簽發是正常等待，不一定是故障。

| 狀態 | 可能停止或等待的條件 | 恢復行為 |
| --- | --- | --- |
| `not-started`／`legacy-untracked` | 尚未開始；或舊資料沒有新狀態紀錄。部分舊 PIN 或未知 token 狀態可能無法判定。 | 舊資料依原有驗證處理；不因缺少紀錄而刪除已有 key。 |
| `pins-pending` | PIN 不完整但 token 已存在，或 PIN 檔案權限、格式不安全。 | 僅在確認 token 不存在時補齊缺少的 PIN，不替換已保存的 PIN。 |
| `token-pending` | token 無法初始化、驗證或存取；已有物件但 token 初始化不完整。 | 在不重設既有授權的前提下繼續初始化；驗證失敗時停止。 |
| `key-pending` | token 指紋改變、物件重複或不符合預期，或 URI／CSR／憑證已出現。 | 尚未發布且沒有物件時建立 key；一個經驗證的部分物件可清理重試；完整 pair 沿用。 |
| `key-ready` | 已確認的 key 遺失、不可用，或 CSR 無法產生。 | 沿用 key 並繼續產生 CSR；不自動換 key。 |
| `csr-ready` | CSR 遺失、與 key 不符；或等待外部簽發。 | 沿用已保存 CSR 與 key；等待有效憑證。 |
| `certificate-pending` | 憑證不符合 CSR／信任要求，或與已保存的憑證不同。 | 驗證相同的身分後繼續發布；不替換已保存的不同憑證。 |
| `ready` | key、token 或憑證驗證失敗。 | 停止使用，不自動更換 key。 |
| `state-invalid` | 建立狀態檔無法讀取、格式／內容不符，或安全檢查失敗。 | 保留資料並調查，不因狀態檔無效而重新產生 key。 |
| `configuration-invalid` | 無法解析 TR-069 bootstrap generation／token／key 設定。 | 修正設定後再查詢，不直接刪除既有身分。 |

## 所有階段的共通阻礙與安全邊界

- TPM、PKCS#11 provider、儲存空間或檔案權限故障，及無法取得安全的寫入鎖，
  都可能阻止建立或繼續；排除暫時故障後仍要重新驗證狀態。
- 已進入 commissioned 階段、commissioning 標記或 reset fence 不允許時，不建立
  bootstrap 替代身分；不得為了排除卡住而清除 factory／commissioned 資料。
- 有憑證或其他發布證據、已提交 key 後 key 遺失、物件重複或狀態互相矛盾時，
  保留資料調查。普通重開中斷可能留下部分物件；只有符合各表的驗證與未發布條件
  才能自動清理或重試，不能假設所有矛盾都是普通中斷。
- `not-started`、`legacy-untracked`、`state-invalid`、`configuration-invalid` 與
  Host 的退役狀態是查詢結果，不全是持久化建立檢查點；`ready` 也不保證目前健康。

## 查詢與驗證限制

候選程式提供 `kms-certctl status bootstrap-store`、`kms-certctl status mosquitto`、
`kms-certctl status ot-mosquitto`、`kms-certctl status dmz-mosquitto`、
`kms-certctl status mqtt`，以及 `kms-certctl tr069-status`。這些回傳最後持久狀態，
詳細錯誤需查 KMS／服務日誌；不要輸出 PIN 或完整 PKCS#11 URI。
MQTT 身分的 `bootstrap_artifacts` 欄位只表示 bootstrap 檔案是否存在且非空；
既有 `cert_exists`／`key_exists` 欄位指向 commissioned 目錄，不能用它們判斷
bootstrap 身分是否完整。這些欄位本身也不能取代 TPM 與憑證驗證。

截至本文件日期，部分主機與隔離 DUT 測試已執行，完整 Enforcing、重開、映像建置
和實際斷電測試尚未完成。不要將候選方案或模擬中斷當成正式映像或實體斷電的驗證結果。

2026-12-29 的暫時候選程式測試中，Permissive 下四個 MQTT 身分及共用 store
回報 `ready`，TR-069 回報 `csr-ready`；切換 Enforcing 後，MQTT bootstrap 服務
重新執行及既有 TR-069 CSR 準備均成功，audit lost 為 0。後續以不同測試掛載
在 Enforcing 啟動候選 KMS 並重複操作也成功；這仍不代表首次建立或重開已通過。
以上候選狀態欄位尚非已建置映像的功能。

## 新映像首次開機驗收（待執行）

1. 部署含候選修正的映像到已確認的未佈建測試 DUT，記錄映像版本、開機 ID、
   開機預設與實際 SELinux 模式。刷寫映像不保證 TPM 與持久資料為空，必須先
   確認測試前置狀態；不可為測試自行清除既有 TPM、factory 或 commissioned 資料。
2. 不手動觸發 MQTT 建立流程，檢查共用 store、Host／OT／DMZ broker 和 MQTT
   client 的自動建立及各自的 `ready` 狀態。驗證 token、TPM key 與憑證公鑰
   相符及憑證用途，不能只檢查狀態或檔案存在。記錄服務結果、AVC 與 audit
   lost 數，且不記錄 PIN 或完整 URI。
3. 依既有 provisioning 流程觸發 TR-069 準備，確認 key 與 CSR 並檢查
   `csr-ready`；取得經授權簽發的憑證後再驗證 activation 與 `ready`。
   等待外部簽發並不等於首次 key 產生失敗。
4. 重開後確認身分仍可使用，並以非敏感的公鑰指紋確認沒有意外換 key。另以
   授權的可拋棄測試身分驗證建立過程中斷後的恢復，與首次開機測試分開記錄。
5. 在 Dev 依相同功能情境比較 Permissive 與 Enforcing；MP 使用 production
   管理介面驗證 Enforcing，不假定 production ADB 可切換模式。保留各自映像、
   政策與開機 ID，未完成的檢查不得標示為通過。

既有 `T95_verify_first_boot.sh` 僅涵蓋 OT、DMZ、MQTT client 的部分檔案與
憑證檢查，不能單獨證明上述 Host、TR-069、key 配對及重開驗收項目。

### DUT 現場候選測試，2026-12-29

使用者批准完整還原並要求不等建置。四個候選檔案暫時寫入現有 DUT，還原後
在 Enforcing 開機：bootstrap store、OT、DMZ 及 MQTT client 由系統自動建立並
回報 `ready`。此映像刻意 mask Host Mosquitto，Host 身分是另外手動要求 KMS
建立，並非自動建立。四個 TPM key 均與各自憑證相符，公鑰各不相同。
TR-069 另行執行 prepare，達到 `csr-ready` 且 CSR 簽章有效；外部憑證尚未簽發。

還原腳本在 Enforcing 的後置查詢因 ADB 無法存取 phase 目錄而誤報；在
Permissive 重播唯讀檢查通過。OT zone 另有啟動 AVC。候選檔案不等同正式建置
映像。第二次 Enforcing 開機後，四個 MQTT 公鑰指紋及 TR-069 CSR 公鑰指紋均
與第一次相同，audit lost 為 0。完整服務、實際斷電、正式映像及 MP 驗證仍待完成。

## Side Effects & Caveats

Bootstrap store 故障可能連帶影響所有依賴它的服務；Host 共用 token 的清理若範圍
錯誤可能傷及其他 key。授權的舊 URI-only 重建會產生新 key，可能使既有信任失效；
TR-069 憑證仍需外部簽發。本文不涵蓋 Factory IDevID，且不代表 Dev／MP 映像已納入
候選程式或已完成 enforcing 與實際斷電驗證。
