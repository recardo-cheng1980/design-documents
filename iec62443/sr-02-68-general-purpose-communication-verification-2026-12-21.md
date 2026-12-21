# SR-02-68 一般用途人對人通訊限制能力驗證

日期：2026-12-21。使用者要求驗證前述 ACL 能力驗收情境。

## 依據與範圍

NDR 5.3 要求 zone boundary 設備提供防護能力，限制控制系統外部使用者／系統
送入的一般用途人對人訊息。ID33 SR-02-68 將此能力定義為依伺服器 IP／連接埠
設定 ACL。使用者負責選定部署政策；未預設禁止服務名單本身不構成未實施。

DUT `12da8485` 的 Zone Firewall active，`Device.X_WNC_Firewall` CLI
提供 zone、來源／目的 IP、協定、目的連接埠、priority、ACCEPT／DROP 及 HitCount。
DUT 已有 nft、dmcli、Python、network namespace、veth 與 IP forwarding。
因此可用隔離端點驗證現有能力，不修改產品程式、映像或正式 zone 的政策。

## 驗證計畫與預期結果

1. 保存服務狀態、規則、public ACL metadata 及原防火牆配置。
2. 建立 `sr68-ext`／`sr68-ctl` namespace，經 DUT 的 `sr68ext0`／`sr68ctl0`
   路由測試流量。使用 `198.18.68.0/30` 與 `198.18.69.0/29`，名稱／網段
   已存在時停止，避免覆蓋其他測試。
3. 由 CLI 新增兩個測試 zone 與僅涵蓋 fixture 的 ACCEPT 規則。
   先確認六條端到端 echo 連線都成功，避免將路由／listener 故障當成阻擋。
4. 由 CLI 對 `198.18.69.2` 的 TCP 25、587、5222、443 設定較高優先度 DROP。
   預期四條連線失敗，DROP counter 至少增加四；相同 IP 的 8443 與另一個
   fixture IP `198.18.69.3:443` 成功，證明連接埠及 IP 範圍沒有過度封鎖。
   呼叫 `RefreshHitCount=true`，等待非同步更新後確認 CLI HitCount 與 nft 一致。
   平常每 60 秒更新的快取值不作即時命中判斷。
5. 停用 DROP，六條連線恢復；重新啟用後，四條禁止流量再次失敗、兩條合法流量成功。
   每次使用新的來源 TCP port，避免既有 conntrack／flowtable 影響新連線驗證。
6. 清理測試 rows、restore 原配置、只重啟 Zone Firewall 以恢復 factory review
   metadata／記憶體狀態，移除 fixture network/process。確認配置語義、原 policy、
   nft 規則、服務與網路恢復，檢查本次 journal／AVC 作為診斷紀錄。

測試：[verify-acl-capability.py](evidence/sr-02-68-2026-12-21/verify-acl-capability.py)。
重跑與結果：[README](evidence/sr-02-68-2026-12-21/README.md)。
有實際 CLI 配置、生成規則、禁止／合法流量與復原證據才判定 Applied。

## 驗證結果與實施狀態

**Apply Status：已實施 Applied（依 ID33 所定義的使用者可配置 IP／port ACL 能力）。**

最新測試於 DUT `12da8485` 的 2026-12-21 16:50:45–16:51:13（UTC+8）完成。
OSTree deployment 為 `ef7cca03a62557fa9db39acf25baa2a218b5927f9c585a424a5b50e762f35ffa`。
實際 firewall binary SHA-256 為
`a41180409fea58f489d79ce466d89b857fd914352c50c805c705c59c5c6327cb`。

| 情境 | 禁止候選端點四條連線 | 合法端點兩條連線 | 結果 |
| --- | --- | --- | --- |
| baseline ACCEPT | 全部可完成 TCP echo | 全部可完成 TCP echo | 6/6 PASS |
| 啟用指定 IP／port DROP | TCP 25、587、5222、443 全部 timeout | `.2:8443`、`.3:443` 可完成 TCP echo | 6/6 PASS |
| 停用 DROP | 全部恢復 TCP echo | 全部可完成 TCP echo | 6/6 PASS |
| 重新啟用 DROP | 四條新連線再次 timeout | 全部可完成 TCP echo | 6/6 PASS |

24/24 連線案例通過；nft DROP counter 從 0 增至 8（包含重傳），
明確 RefreshHitCount 後 CLI 亦回報 8。規則可由產品 CLI 配置、生成並實際消費，
不能將使用者尚未定義正式禁止端點名單視為產品未提供此能力。

七項 cleanup 檢查全部通過：配置語義／factory review metadata 恢復、
臨時 namespace／veth／zone names／policy rules 移除、原有服務狀態恢復。
Zone Firewall、OT/IT zones、KMS、IDevID MQTT trigger 與 WebUI 均 active。
最新測試區間的 kernel journal 查詢成功，AVC denial records=0；SELinux
仍為 Permissive，依使用者既有指示排除於本項狀態判定，未宣稱 enforcing 驗證。

完整結果：[packet-test-result.json](evidence/sr-02-68-2026-12-21/packet-test-result.json)。
初始測試腳本對 dmcli 成功退出碼／addtable 編號格式的判讀問題另存為 preflight
observation，已修正並恢復配置；這些未進入連線測試的結果不代表產品 ACL 失敗。
第一輪通過結果保留於 `packet-test-first-pass.json`；上述判定採用已補齊 CLI refresh
與有效 journal timestamp 的最新測試結果。

## Side Effects & Caveats

測試使用臨時 zone／政策和隔離網段，會生成少量連線、audit、HitCount 記錄。
清理時重啟 Zone Firewall，可能重置 rule counters／flowtable；不重啟 OT/IT/DMZ
zone services，不調整正式服務政策。原配置在 `/run` 的 owner-only 目錄備份，
不得將備份內容或其他秘密寫入報告。

這是 DUT 上跨 namespace 的實際軟體轉送測試，非實體 WAN 網路或真正社群／郵件
應用互通測試。驗證 IP／port ACL 能力，不宣稱能辨識所有加密應用或共享 CDN
內容。正式禁止端點由部署者配置；現有連線撤除、IPv6、斷電持久性不在本次範圍。
使用者此前要求排除 SELinux 於此項判定；AVC 僅記錄，未變更 SELinux 模式或政策。
