# SR-02-13-1 重審與實作補齊計畫

日期：2026-12-21。依據：ID33 v0.4「標準 from Standard」A20:H20，CR 1.14。
先前重審已完成唯讀能力查核；本次僅修訂 Excel／Markdown 的條件式適用描述。
以下 DUT／測試資料保留為先前查核快照；功能修改及認證測試為待審查計畫，
僅依實際選用的適用場景執行。

文件：[ID33 Excel](ID33_產品安全需求規格表_v0.4.xlsx)、
[ID33 Markdown](ID33_產品安全需求規格表_v0.4.md)、
[ID58 Excel](ID58_產品安全設計最佳做法清單_v0.4.xlsx)、
[ID58 Markdown](ID58_產品安全設計最佳做法清單_v0.4.md)。
查核紀錄與重跑方式：程式碼工作區的 `tests/dut/iec62443-id58-v04/README.md`。
證據目錄保留於 `uct-iq9075` 工作區，未隨 `design-documents` 文件發布。

## CR 1.14 條件式適用澄清（2026-12-21）

產品若使用對稱密鑰認證，應提供部署金鑰的能力與保護機制。CR 1.14 原文
已以「For components that utilize symmetric keys」限定適用條件；本次
同步 ID33／ID58 的描述，避免將「支援」或範例誤讀為必須啟用某種認證。

- 以產品／部署實際選用的認證方式及有效配置確認適用場景，對那些場景驗證
  (a)–(d)。支援但未選用的 PSK 不要求啟用；單一時刻沒有 SA 也不等於沒有適用場景。
- IPsec 可依需求採 PSK 或憑證式公開金鑰認證；不為了符合 CR 1.14 強制採 PSK。
  憑證式 IPsec 依 CR 1.8／1.9 評估。
- TPM HMAC、KMS 封存及 SNMPv3 是可選的實作／場景。沒有選用某機制不構成
  必備功能缺失，也不要求新增未採用的認證功能。
- 先確認實際使用清單；若無適用的對稱認證場景，依適用性紀錄評估 N/A。
  本次文字修訂保留既有部分實施／待驗證狀態，不假稱完成新的 DUT 測試。

## 重審結論與判定修正

SR-02-13-1 改列「部分實施／待驗證 Partially implemented / Verification pending」。
TPM、IPsec、SNMPv3 與 KMS 已有相關能力，但完整 CR 1.14 證據尚未齊備。
ID58 的選項工作表及對照頁已同步增加此狀態；其餘 80 筆 Practice 保持不變。

對實際使用的對稱密鑰認證場景，CR 1.14 的明文要求是：(a) 使用對稱密鑰建立相互信任；(b) 安全保存共享秘密；
(c) 限制共享秘密存取；(d) 認證演算法及密鑰符合 8.5，並依 ID33 對應 CR 4.3。

修正原判定的三個問題：

1. `snmpd inactive` 或沒有現用 IKE SA 只能說明本次沒有認證交易可供觀察，
   不能證明產品缺少認證能力。SNMP recipe 刻意預設停用，以減少預設暴露。
2. KMS／TPM 封存是可採用的保護機制；CR 1.14 沒有指定所有消費端必須接入 KMS。
   輪替與撤除是依風險制定的最佳做法，不能獨立取代對 CR 1.14 (a)–(d) 的判定。
3. TPM 封存及 AES 資料加密不等於完整認證。TPM HMAC 能提供對稱密鑰認證的
   運算基礎，仍需應用整合共享密鑰來源、身分綁定、防重放、驗證及授權流程。

本次未重新確認實際使用清單，因此保留「部分實施／待驗證」。確認產品／部署
沒有實際使用的對稱認證場景時，可依適用性紀錄評估「不適用」。

## ID33 修訂文字

> 產品若使用對稱密鑰認證，應提供部署金鑰的能力與保護機制。此要求僅適用於實際採用對稱密鑰認證的情境；IPsec 的 PSK 或憑證式公開金鑰認證可依產品需求選擇，不強制使用 PSK。

此段明定條件式適用與金鑰部署／保護能力，保留 IPsec 認證方案選擇。
CR 1.14 原文、ID、其他需求內容及工作表均保留。

## 已確認的來源與 DUT 證據

以下為先前重審資料；本次文件修訂沒有重新驗證 DUT。

原始碼 checkout：`4d48a74485ef46112a6467cba839c6a07d781272`。
原始 DUT 影像：`v00.01.03.05ex / a77a4fa60_20261213_160407`；
ADB `12da8485`、SoC `1347938443`。本次唯讀重審開始於 `2026-12-21T13:23:59+08:00`。
目前 checkout 與已安裝 KMS 不完全相同，部署證據須以 DUT 實際程式為準。

| 要求／能力 | 已有證據 | 尚需完成 |
| --- | --- | --- |
| TPM 對稱認證運算 | `tpm2_getcap` 確認 HMAC、KEYEDHASH、SHA-256、`TPM2_CC_HMAC` 與 `HMAC_Start` | 尚未建立認證金鑰或驗證應用／對端；capability 查詢不代表認證流程通過 |
| (a) 相互信任 | IPsec HAL 的 local／remote 均支援 `auth=psk`；SNMPv3 有 USM 佈建驗證流程 | 正確／錯誤共享密鑰、身分綁定與防重放的實際交易；單向 trap 不代表完整相互信任 |
| (b) 安全保存 | VPN profile 從建立即 `0600`、不經 symlink；KMS 有封存 KEK、AES-GCM 與 Key Wrap | VPN PSK 實際 PSM、備份與還原路徑；不能用 KMS 目錄權限代替 PSM 保存證據 |
| (c) 限制存取 | `/etc/snmp/snmpd.conf` 為 `root:root 0600`；KMS 敏感目錄 `0700` | PSM/RBUS 授權、USM store、所有實際讀者與父目錄；正常／未授權帳號測試 |
| (d) 演算法／密鑰強度 | IPsec 有強演算法白名單；DUT 可用 AES-GCM、HMAC-SHA2-256、MODP-2048／ECP-256；SNMP 有 SHA-2／AES 及強密碼檢查 | 實際協商、密鑰產生／輸入政策與各產品支援模式；不能從密碼長度推導真實熵 |

具體來源：

- `meta-wnc/recipes-wnc-source/hal-vpn/files/src/hal_vpn_ipsec.c`：PSK／pubkey、強 proposal、私鑰檔案安裝。
- `meta-wnc/recipes-wnc-source/hal-vpn/files/include/safe_util.h`：`safe_fopen_private` 與 proposal 驗證。
- `meta-wnc/recipes-wnc-source/ccsp-vpn-agent/files/source/VpnSsp/vpn_handlers.c`：PSK 格式／長度與 write-only 讀取介面。
- `meta-wnc/recipes-wnc-source/ccsp-vpn-agent/files/source/VpnSsp/ssp_main.c:1082–1085`：PSK 明文寫入 PSM 的既有 TODO。
- `meta-wnc/recipes-core/rdkb-webui-spa/files/jstapi/snmp_config.jst`：USM、強密碼、認證驗證、回復及秘密清除流程。
- `meta-wnc/recipes-networking/net-snmp/net-snmp_%.bbappend`：設定檔 `0600`、支援演算法及預設停用。
- `meta-wnc/recipes-security/kms-cert-manager/files/kms-cert-manager.py`：`SymmetricKeyManager`；已查範圍未找到 TPM HMAC 對端認證應用流程。

DUT 的 strongSwan 為 active、IKE SA=0；SNMP loaded/inactive。
`/nvram` 為 `0777`，`/nvram/bbhm_bak_cfg.xml` 為 `0644`；沒有讀取備份內容，
因此不能宣稱它含 PSK 或已發生洩漏。實際 PSM unit 名稱為 `PsmSsp.service`，
先前按 `CcspPsmSsp` 名稱查到 not-found 不代表 PSM 未安裝。

## VPN 使用 key file 的可行性與選擇

| 方案 | 現有程式支援 | 對應與限制 |
| --- | --- | --- |
| 憑證＋私鑰檔案 | 已支援 `AuthenticationMethod=Certificate`，以及 `LocalCertificate`、`PrivateKey`、`CACertificate`；HAL 使用 `auth=pubkey` | 主要對應 CR 1.8／1.9；雙方需可信 CA、符合身分的憑證及私鑰。此路徑不是僅輸入任意 key file |
| PSK 存入受限檔案 | HAL 已產生 `0600` 的含 PSK profile | 仍是 PSK／CR 1.14；移至檔案不會自動提高熵、解決 PSM 備份或改成公開金鑰認證 |
| TPM 內 HMAC 認證金鑰 | TPM 硬體運算可行 | 需認證應用與對端協定整合；現有 KMS sealing 不等於已提供該協定 |
| TPM 內私鑰供 IPsec pubkey 使用 | 未由本次查核證明現有檔案路徑支援 | 需另行驗證 PKCS#11／TPM signer 整合；不能宣稱現行 key-file 方案的私鑰永不離開 TPM |

現有 HAL 會從 `/nvram/certs/` 複製私鑰至 swanctl 的 private 目錄，mode 為 `0600`。
憑證方案需驗證所有副本、載入失敗與刪除流程；不得因採用私鑰檔就忽略其保護。
若量產選擇憑證式 VPN，須明確定義 PSK 是否仍可啟用，並依剩餘對稱認證入口
（例如實際採用的 SNMPv3）評估 CR 1.14；不能僅切換一條 VPN 就將整項判為不適用。

## 補齊計畫、檔案與預期成果

### 1. 先完成範圍及可重現查核

先列出產品／部署實際選用的認證場景，區分 IPsec PSK、Certificate、SNMPv3
與其他實際使用的對稱認證入口；未選用場景不要求新增或啟用。
逐一記錄秘密來源、真正 owning component、保存／備份位置、消費帳號與認證協定。
以 metadata／授權測試追查 PSM，避免輸出秘密值；先重現缺口，再決定修補。

按實際使用場景選擇計畫中的 `tests/dut/symmetric-authentication/README.md`、
`verify-ipsec-auth.sh`、`verify-snmpv3-auth.sh`、`verify-secret-access.sh`。
README 應連回本計畫，測試須分開記錄 PASS／FAIL／SKIP 與未滿足的前置條件。

### 2. 修正已確認的測試誤判

現有指令：

```sh
python -m pytest -q -p no:cacheprovider \
  meta-wnc/tests/static/test_vpn_ipsec_proposal_policy.py \
  meta-wnc/tests/static/test_snmp_config_jst_behavior.py
sh tests/host/T170_snmp_agent_policy_test.sh
```

觀察：第一組 **34 passed／1 failed**，T170 **PASS=1 FAIL=0 SKIP=0**。
系統 Python 最初缺少 pytest；已在隔離的 `/tmp/sr-02-13-1-review-venv` 安裝並重跑。
全部輸出保存於 `sr-02-13-1-existing-tests.json`。

失敗的 `test_prebuilt_subagent_install_follows_snmpd_lifecycle` 以字串不存在作判斷，
命中 prebuilt recipe 的 `if [ "disable" = "enable" ]; then` 不可達分支。
這是目前程式與測試斷言的衝突，不能當作已執行的 service restart 或 DUT 認證失敗。

計畫修改 `meta-wnc/tests/static/test_snmp_config_jst_behavior.py` 的相關案例，
新增 `tests/host/T330_snmp_subagent_install_behavior_test.sh`，以沙箱、stub systemctl
執行取出的 postinst。涵蓋 `$D` 非空、DUT SNMP active／inactive 與缺少 systemctl；
驗證 active 才請求正確 master restart、inactive 不啟動 agent，也不強制 enable。
預期修正行為證據與誤判；不刪除字串只為讓靜態測試通過。

### 3. 依重現結果修補秘密保護

候選檔案與觸發条件：

| 候選檔案 | 何時修改／目的 | 預期成果 |
| --- | --- | --- |
| `ccsp-vpn-agent/.../ssp_main.c`、`vpn_handlers.c` | 若 PSM 保存／讀取授權不能滿足已定義邊界，修正 PSK save/load 與 migration；不得只改 UI | 未授權者無法讀取秘密；失敗不回落至較弱儲存，既有設定可明確遷移或拒絕 |
| `hal-vpn/.../hal_vpn_ipsec.c`、`include/safe_util.h` | 若直接 HAL API 可繞過格式、強度政策或安全檔案條件，於 owning API 補驗證 | UI／RBUS／直接 API 一致；錯誤輸入拒絕且秘密不出現在 argv／日誌 |
| `jstapi/snmp_config.jst`、SNMP owning service／recipe | 若新建、還原或 crash 路徑的主設定／USM store 權限或秘密殘留不符合邊界，修正發布、回復與清除 | 正常、失敗、重新開機的秘密保護一致，既有使用者保留 |
| `meta-wnc/recipes-ccsp/ccsp/ccsp-psm.bbappend` | 若 owning PSM package 的 mode／service 存取需修正，在 owning package 修補 | 直接由 `do_install` 與必要 runtime owner 管理；不粗改整個 `/nvram` |
| KMS owning recipe／module | 僅在選擇 KMS 為實際儲存方案時增加明確介面、授權及依賴 | 消費端確實使用保護機制；沒有 source-only 或 silent fallback |

加密儲存不是唯一符合方式，也不能取代存取授權。若選擇 TPM／KMS 保護，須把
sealed secret 的 owner／mode、key ID、用途、重啟行為與錯誤處置明確化。
敏感材料採必要 owner-only mode；任何 group reader 需有具體理由。
掃描既有消費者後才縮小權限，避免破壞 PSM、VPN 或其他 RDK 元件。

### 4. 選擇認證路徑並補端到端證據

憑證式 VPN 優先驗證現有功能，不必為了測試新增第二套 VPN 實作。
使用可控 lab peer／測試信任材料，驗證正確憑證、錯誤 CA、過期憑證、身分不符、
憑證／私鑰不匹配及載入失敗。撤銷與最低強度按 CR 1.8／1.9 獨立結案。

實際採用的 PSK／SNMPv3 路徑才執行以下測試：正確密鑰成功、錯誤／缺少密鑰拒絕、錯誤身分
拒絕、重放拒絕、未授權秘密讀取拒絕、協商強度、重新開機及設定失敗回復。
輪替／撤除測試依已核定生命週期政策執行，不冒充額外的 CR 1.14 明文要求。

如正式採用 TPM HMAC 對端認證，計畫於 KMS owning module／recipe 增加受授權的
運算介面與最小依賴，及 `tests/dut/symmetric-authentication/verify-tpm-hmac.sh`。
必須先定義雙方共享密鑰的核准佈建方式、用途／身分綁定、隨機 challenge、方向標記、
時效／重放控制、MAC 比對與失敗授權處置；限制 HMAC 介面，避免成為任意簽章 oracle。
測試用獨立材料，不能以 bootstrap identity 自動替代 factory／commissioned 信任。

### 5. DUT 可行性、測試及建置閘門

DUT 已有 `swanctl`、`snmpget`、`snmpwalk`、`snmpd`、`ip` 與 `unshare`。
Kernel 有 `CONFIG_NET_NS=y`、XFRM／ESP／AES／GCM，且 veth module 已安裝。
因此具備規劃隔離測試的基礎，但 namespace 建立、獨立 charon socket、SELinux 權限
及 peer 拓撲尚未實際驗證；這些前置條件失敗時，應記錄受阻並安排可控 lab peer，
不能宣稱網路命名空間測試已可運行。

每項功能修改均須有 `tests/host/` 或 `tests/dut/symmetric-authentication/` 的可重跑
測試與結果。實作前須依 AGENTS.md 完成計畫審查；實作後先由 debug-iq9-remote
進行 on-the-fly DUT 驗證，檢查服務、journal 與 AVC，再決定是否觸發 BitBake。
目前 SELinux 為 Permissive，不能據此判定 enforcing 相容。若需要 policy 修改，
僅增加可解釋的最小權限，並完成 enforcing 行為的驗證。

如需要映像建置，使用 QLI 2.0 的 `DISTRO=qcom-distro-selinux` 工作流程。
沒有通過 DUT 驗證及測試 artifact 前不觸發建置。本次沒有執行功能修改或建置。

## 結案條件

1. 確認實際使用的對稱認證場景及適用性；若有適用場景，列出每個 CR 1.14 (a)–(d) 對應證據。
2. 對適用場景確認真正秘密保存及授權邊界，完成正常／負向／重啟驗證。
3. 若採 TPM HMAC，證明應用／對端流程而非只有 getcap／sealing；若採憑證 VPN，
   獨立完成 CR 1.8／1.9，並評估剩餘實際使用的對稱認證入口。
4. 若實際選用場景需功能修補，修正相應測試誤判，完成新增功能測試與 DUT on-the-fly 驗證。
5. Excel、Markdown、來源／DUT 版本及狀態一致；依適用性及證據判定已實施或 N/A。

## Side Effects & Caveats

本次文件修訂不改動產品 code、service、金鑰、工廠參數、TPM store 或影像。
先前重審曾建立臨時隔離 pytest 環境；本次未重新執行測試，既有 test failure 保留。
未建立 TPM 認證金鑰、啟動 SNMP、改 VPN、匯入憑證或執行故障／重放測試。

未來 PSM／權限修正可能影響其他讀者及備份相容性；VPN 認證切換需要對端配合，
可能中斷既有 tunnel。憑證方案引入 CA、有效期與撤銷管理責任，私鑰檔案副本也須保護。
TPM HMAC 若新增應用介面，會增加佈建與授權邊界；不得混用 bootstrap／factory／
commissioned stores 或把本地 bootstrap 能力當作已授權工廠身分。
測試 peer、正式信任材料與產品支援範圍仍是待確定的前置條件。
