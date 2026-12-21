# SR-02-31-1 / CR 3.6 evidence review — 2026-12-21

**Apply Status：部分實施／待驗證
Partially implemented / Verification pending。**

完整符合性尚未證實，但將已部署的服務層能力概括成「未實施」不夠精確。
本次確認實際設定與本機寫入；沒有對 production services 注入故障或操作
外部製程輸出。

## Requirement and scope

已核對 ID33 v0.4 `標準 from Standard!A39`：

> Components that physically or logically connect to an automation process
> shall provide the capability to set outputs to a predetermined state if
> normal operation as defined by the component supplier cannot be maintained.

該列的產品描述明定遠端日誌失聯時的本機保存、有限磁碟輔助佇列／重試與
恢復續傳，以及 LDAPS 不可達時的有效 SSH certificate／本機帳號管理。
不能把任意外部 actuator 都假定成本產品的輸出，也不能只用 systemd restart
推論所有適用製程／邏輯輸出都具有預定安全狀態。

## 本次已確認

2026-12-21T07:36:27Z 的 DUT 結果見
[service evidence](evidence/sr-02-31-1-2026-12-21/dut-service-evidence.json)。

| 項目 | 實際結果與證據範圍 |
|---|---|
| 本機保存 | Host `omfile` 寫 `/var/log/unified.log`，與 optional remote action 分離；新診斷 marker 成功寫入，file mode 0600 |
| 遠端日誌服務 | `rsyslog-forward` loaded、active/exited；是配置用 oneshot |
| 佇列與重試 | `LinkedList`／`host-remote`，100m、10,000 筆、saveOnShutdown on、resumeRetryCount -1 |
| KMS | active，on-failure、10 秒 restart 延遲 |
| Operational MQTT agent | active，on-failure、15 秒 restart 延遲，實際 WatchdogUSec 45 秒 |
| IoT control bridge | active，on-failure、10 秒 restart 延遲；這只確認程序恢復政策 |
| Source/deployment | rsyslog forward runner 及 unified Host config 的 SHA-256 均與 source 相符 |
| SSH trust | 前次同日有效設定檢查確認 Host/OT/DMZ/IT 的實際 User CA 均存在；同日真實 LAN→DMZ→Host certificate SSH 也已成功 |

因此原先「forward unit not-found、佇列未配置、User CA 不存在」的理由
已過時。也不能沿用舊 snapshot 的 MQTT WatchdogUSec=0：目前為 45 秒。

## 尚未充分證實的部分

1. **完整輸出對照。** 尚未取得／核實涵蓋所有實際適用製程與邏輯介面的
   normal-operation limits、失聯／逾時 trigger、預定輸出值／狀態、恢復條件
   對照及對應 acceptance evidence。現有文件對服務層情境有描述。
2. **故障與恢復的完整驗證。** 本次未證明遠端日誌斷線時的 queueing、
   reconnect 後 marker receipt、持久 queue 的 restart recovery，以及
   LDAPS 不可達時的當前 SSH 管理路徑。正常寫入與配置檢查不能替代這些案例。
3. **容量邊界。** 本次未實測 queue 滿載時的阻塞／丟棄／告警與恢復策略。
   已配置容量上限和重試，不能據此宣稱所有滿載或斷電邊界均已驗證。

既有測試有正向證據：`tests/dut/host-only-rsyslog/README.md` 記錄
2026-11-12 失聯後恢復的 marker receipt；service-watchdog README 記錄
2026-12-17 的多項 native/external recovery。這些是已有的部分能力證據，
沒有在本次重跑，也不涵蓋所有適用輸出和容量邊界。

「尚未證實」在此表示缺少完整 acceptance evidence，不表示本次已觀察到
錯誤安全輸出、資料遺失或故障恢復失敗。

## Side Effects & Caveats

本次唯讀 production configuration/source inspection，另以 systemd-cat
產生普通診斷 marker 來確認本機寫入。沒有改設定、restart services、封鎖
網路、撤銷身分或操作外部設備。Marker 會保留在正常日誌並可能經現有
forwarding action 傳送。SELinux 依使用者指示排除。

Test steps：[README](evidence/sr-02-31-1-2026-12-21/README.md)。

Same-day public SSH evidence: [SR-02-28 real LAN SSH](sr-02-28-ssh-cli-verification-2026-12-21.md). This does not establish the LDAPS-unreachable case.
