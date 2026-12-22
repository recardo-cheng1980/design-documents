# SR-02-54 清冊描述與 SFP／DDMI 可行性查核

日期：2026-12-22。使用者要求展開 ID58 的清冊描述，並查核 DUT 是否能提供
SFP 識別與 DDMI 診斷資訊。這是文件修訂與既有能力查核，不修改產品程式。

## 計畫與修訂範圍

1. 核對 ID33 SR-02-54：Web／CLI 提供韌體版本、裝置 MAC、MAC 位址表、
   埠狀態與 SFP 模組資訊（DDMI）。將 ID58 籠統的「版本／網路介面／模組清冊」
   展開為具體欄位；保留原有 Not applied 狀態與原因，不冒稱本次完成全項驗證。
2. 透過 debug-iq9-remote 唯讀查核 DUT agent、資料模型、SFP interface、
   I2C alias、模組可讀性、實際 Web endpoint 及 CLI 值。不得寫 I2C 控制寄存器。
3. 以安裝檔案雜湊、相符建置 binary／編譯命令與函式呼叫確認 DDMI feature。
   現有 host contract tests 只證明 source contract，不替代真實模組測試。
4. 同步 ID58 Markdown／Excel、修訂紀錄與對照來源，附本報告及 public evidence。
   檢查一致性、其他項目／Excel 擴充保留、`git diff --check`，以最新 GitHub main
   為基底發布，保留同時進行的文件更新。

## 建議的詳細描述

透過 Web UI 與 CLI 提供欄位定義一致且可供稽核查閱的元件清冊，包含韌體版本、
裝置 MAC 位址、MAC 位址表（MAC、所屬埠及 VLAN）、各埠的管理／連線狀態、
速率及雙工模式，以及 SFP 模組的在位狀態、廠商、型號（料號）與序號。
模組支援 DDMI 時，提供溫度（°C）、供電電壓（V）、傳送／接收光功率（dBm）；
明確區分有效讀值、無模組、不支援及讀取失敗，避免將空值或預設零值當成有效
診斷資料。兩種介面的識別資訊、狀態及單位應一致，讀值可因更新時間而不同。

這是需求／最佳做法的詳細描述，不是所有欄位已在現行 DUT 實施的聲明。
本次沒有查核韌體／MAC table／所有埠，因此不重新判定完整 SR-02-54。

## DUT 結果

2026-12-22 09:20–09:25 UTC+8，DUT ADB `12da8485`。
SFP agent 與 WebUI active，runtime SFP interface=`eth0`，platform MAC=`23000000.ethernet`，
I2C alias `/dev/i2c-sfp -> i2c-0`。

| 能力 | 現有實作／測量 | 判定與限制 |
| --- | --- | --- |
| SFP 在位狀態 | CLI `ModulePresent=false`、`Status=NoModule`；I2C 0x50 offset 0 單一讀取失敗 | agent 未偵測到可讀模組；不能據此證明實際未插入或完全排除硬體接線問題 |
| 廠商／料號／序號 | HAL 有 A0 讀取；CLI 及 Web 共用同一資料模型 | 介面存在，目前空值；真實模組識別尚未驗證 |
| 製造日期 | CLI `DateCode` 存在，Web endpoint 未輸出 | 尚未提供 Web／CLI 全欄位一致性；本次詳細描述未新增日期要求 |
| DDMI 溫度／電壓／Tx／Rx 光功率 | HAL 有 A0 byte 92 支援檢查及 A2 96–105 讀取／換算；CLI／Web 有欄位 | 現行 agent 未啟用 DDMI feature，不能在此映像宣稱真實讀值可用 |
| 雷射偏壓 TxBias | HAL／CLI 有欄位，Web endpoint／頁面沒有 | 如需兩種介面均提供此值，須另行功能修改；本次未將它加入共用欄位要求 |
| 模組類型／波長 | Web endpoint 固定為空字串；頁面未呈現有效值 | 未完整實施，不列入本次已具備能力 |
| DDMI 告警／門檻／外部校正 | 本次檢視未見公開資料模型與完整處理 | 不宣稱支援，也未新增為本次最佳做法要求 |
| Web／CLI 對照 | 實際 HTTPS GET 與 CLI 11 個共用欄位一致；未登入 GET=401，synthetic session GET=200 | 證明目前無模組狀態下的欄位傳遞，不證明真實 DDMI 或實際帳號登入 |

安裝 `/usr/sbin/CcspSfpSsp` SHA-256：
`8dd2c257de73700b0199cb2e83acc6e280aa6842d548e1445865054529f99c5b`，
與此 workspace 的已打包 binary 完全相同。其對應編譯命令未含
`FEATURE_SFP_DDM`；安裝 binary 的 `poll_sfp_once` 未呼叫 `hal_sfp_get_ddm_info`。
source recipe 的 `PACKAGECONFIG` 預設為空，`ddm` 需明確啟用；不能只因 binary
含有 HAL 函式或 DDM parameter strings 就判定 runtime 會讀取 DDMI。

安裝的 `sfp_status.jst` 與 `SfpSsp_dm.xml` 均與 source 完全相同。
現有八項 source contract tests 通過。Web／CLI 共用的 11 個欄位對照通過，
temporary session 清除，兩個服務仍 active。DDM.Supported=false 時 CLI 的
`0.00`／`0.0000` 是 placeholder，Web 頁面顯示不支援，不是有效光學診斷資料。

重跑與完整證據：[README](evidence/sr-02-54-sfp-20261222/README.md)。

## 可行性結論

SFP 識別與基本 DDMI 的 HAL／資料模型／Web 基礎存在，可實現基本共用欄位。
現行 DUT 映像沒有啟用 DDMI，也沒有可讀的實體模組，故完整功能尚未完成驗證。
若進入功能修補，必須先依 AGENTS.md 另列計畫、啟用正確 owning source／package
的 DDMI build option，確認所用模組的支援／校正模式，再以真實模組與失敗情境
完成 DUT 驗證；本次不修改程式或建置映像。

## Side Effects & Caveats

唯讀查核沒有重啟服務、插拔模組、改配置或寫 I2C 控制寄存器。I2C 測試只選定
已知 SFP bus/address 的一個 offset，不做 bus scan 或 register dump。
Web GET 使用獨立 owner-only synthetic session，測後已清除；不是實際登入、
LAN path 或 TLS trust 驗證。HTTPS context 關閉憑證驗證，僅測 endpoint 資料。
DDMI optical values 不適用於所有銅纜／不支援模組；缺少真實模組證據不等同
產品完全沒有模組識別能力。SELinux 依使用者既有指示排除狀態判定。
