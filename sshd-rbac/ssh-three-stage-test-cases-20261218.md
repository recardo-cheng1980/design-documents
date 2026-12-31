# SSH 三階段完整測試案例與預期結果

日期：2026-12-18  
範圍：Restored、Provisioned、Commissioned；每階段 96 個情境，共 288 個 stage／case 組合。  
狀態：**測試計畫與預期結果；本文件不表示實測已完成或全部通過。**

實測證據：[2026-12-31 Bootstrap Permissive SSH 與完整 AVC 紀錄](evidence/2026-12-31-bootstrap-permissive/README.md)。

## 必要測試條件（端到端）

- 憑證由正式 `/api/v2/ssh-sign/:plane` 簽發。
- 從 `remote.dut` 實際 SSH 登入 DMZ／IT。
- Host／OT 的憑證第二跳使用 `dmzctl import <role> <ticket>` 傳入私鑰與憑證，再執行 `connect <role> <ticket>`；成功案例須確認目標 shell、`help` 與退出回原 DMZ session 的流程。

憑證申請可由 Linux 控制端完成；SSH、匯入與 custom shell 操作必須由 `remote.dut` 發起。預期拒絕案例依各 stage／case 記錄第一 hop／第二 hop 的拒絕結果；未到達目標不能視為目標驗證通過。

## 測試規則

- 所有 SSH client session 均由獨立 LAN client 發起。DUT 僅擔任 server、受控 transit，以及行政驗證通道。
- User1 的密碼方式與 SSH certificate 方式分別驗證，兩者不依賴 LDAPS。
- Host／OT 第二 hop 一律使用該目標的本地 User1 帳號，以及目標接受的 User1 密碼或 SSH certificate。
- 第一 hop 使用 User2 時，保留原本 LDAP-authenticated DMZ session，在該 session 直接用目標 User1 credentials 建立第二 hop；不結束 session，也不重新登入 DMZ。
- Host／OT 不直接使用 LDAP 帳號驗證第二 hop。DMZ 保留 User2 身分；目標 sshd 獨立驗證 User1。
- Offline 僅表示 DUT 無法連接 LDAPS server（TCP 636）；其他網路保持可用。測試前後都必須證明 LDAPS 不可達。
- Restored 尚未安裝 factory SSH User-CA trust；CA-issued SSH certificate 預期被拒絕。不得注入替代 CA 以強迫測試成功。
- Local password 成功案例的前提是該 plane 已啟用 password gate，且帳號不被首次改密碼／到期狀態阻擋。測試 fixture 暫時調整 last-change date，保留原始 password hash，結束後精確還原。
- Restored／Provisioned 的 Live LDAP 未就緒，不代表 SSSD cache 一定不存在；若發生 cached login，必須另外記錄，不能當作 Live LDAP 成功。

## 完整登入路徑與帳號

| 目標 | 登入路徑 | User1 | User2 |
|---|---|---|---|
| DMZ | LAN → DUT:2220 → 172.31.0.20:22 | hostadmin、auditor、otadmin、otoperator、dmzadmin | hostadmin01、auditor01、otadmin01、otoperator01、dmzadmin01 |
| IT | LAN → DUT:2230 → 172.31.0.30:22 | itadmin | itadmin01 |
| Host | LAN → DUT:2220 → DMZ 受控 transit → 172.31.0.1:22 | hostadmin、auditor | 保留 DMZ 的 hostadmin01／auditor01 session，第二 hop 使用 hostadmin／auditor |
| OT | LAN → DUT:2220 → DMZ 受控 transit → 172.31.0.10:22 | otadmin、otoperator | 保留 DMZ 的 otadmin01／otoperator01 session，第二 hop 使用 otadmin／otoperator |

## 驗證方式與結果定義

| 縮寫／結果 | 定義 |
|---|---|
| P | 本地 User1 password |
| C | 目標 plane 接受的 CA-issued User1 SSH certificate，搭配相符 private key |
| P → C 等組合 | DMZ 第一 hop 方法 → Host／OT 第二 hop 方法；兩 hop 分別驗證 |
| LDAP → P／C | User2 LDAP DMZ 第一 hop → 同一 session 的目標 User1 password／certificate 第二 hop |
| 第一 hop 拒絕 | 未通過 DMZ／IT 驗證；Host／OT 目標尚未被測到 |
| 第二 hop 拒絕 | 已通過 DMZ，Host／OT 拒絕目標驗證 |
| Live LDAP 未就緒 | 該階段不具備 live LDAP login readiness；cached login 必須另列 |
| Live LDAP 第一 hop 不可用 | 無法以 live LDAP 完成 User2 第一 hop，所以完整 live LDAP workflow 不適用；cached workflow 不得冒充 live workflow |
| Live LDAP 登入成功 | 同時取得 SSH → PAM → SSSD 的成功及 LDAP server bind 成功證據 |

## S001–S028：User1，LDAPS 網路可達

條件：LDAPS 網路可達／密碼啟用。

| Case | 目標 | 帳號／第二 hop 帳號 | 驗證方法 | Restored | Provisioned | Commissioned |
|---|---|---|---|---|---|---|
| S001 | DMZ | hostadmin | P | 成功登入 | 成功登入 | 成功登入 |
| S002 | DMZ | hostadmin | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S003 | DMZ | auditor | P | 成功登入 | 成功登入 | 成功登入 |
| S004 | DMZ | auditor | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S005 | DMZ | otadmin | P | 成功登入 | 成功登入 | 成功登入 |
| S006 | DMZ | otadmin | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S007 | DMZ | otoperator | P | 成功登入 | 成功登入 | 成功登入 |
| S008 | DMZ | otoperator | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S009 | DMZ | dmzadmin | P | 成功登入 | 成功登入 | 成功登入 |
| S010 | DMZ | dmzadmin | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S011 | IT | itadmin | P | 成功登入 | 成功登入 | 成功登入 |
| S012 | IT | itadmin | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S013 | Host | hostadmin | P -> P | 成功登入 | 成功登入 | 成功登入 |
| S014 | Host | hostadmin | P -> C | 第二 hop 拒絕 | 成功登入 | 成功登入 |
| S015 | Host | hostadmin | C -> P | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S016 | Host | hostadmin | C -> C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S017 | Host | auditor | P -> P | 成功登入 | 成功登入 | 成功登入 |
| S018 | Host | auditor | P -> C | 第二 hop 拒絕 | 成功登入 | 成功登入 |
| S019 | Host | auditor | C -> P | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S020 | Host | auditor | C -> C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S021 | OT | otadmin | P -> P | 成功登入 | 成功登入 | 成功登入 |
| S022 | OT | otadmin | P -> C | 第二 hop 拒絕 | 成功登入 | 成功登入 |
| S023 | OT | otadmin | C -> P | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S024 | OT | otadmin | C -> C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S025 | OT | otoperator | P -> P | 成功登入 | 成功登入 | 成功登入 |
| S026 | OT | otoperator | P -> C | 第二 hop 拒絕 | 成功登入 | 成功登入 |
| S027 | OT | otoperator | C -> P | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S028 | OT | otoperator | C -> C | 第一 hop 拒絕 | 成功登入 | 成功登入 |

## S029–S056：User1，僅 LDAPS 不可達

條件：僅 LDAPS 不可達／密碼啟用。

| Case | 目標 | 帳號／第二 hop 帳號 | 驗證方法 | Restored | Provisioned | Commissioned |
|---|---|---|---|---|---|---|
| S029 | DMZ | hostadmin | P | 成功登入 | 成功登入 | 成功登入 |
| S030 | DMZ | hostadmin | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S031 | DMZ | auditor | P | 成功登入 | 成功登入 | 成功登入 |
| S032 | DMZ | auditor | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S033 | DMZ | otadmin | P | 成功登入 | 成功登入 | 成功登入 |
| S034 | DMZ | otadmin | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S035 | DMZ | otoperator | P | 成功登入 | 成功登入 | 成功登入 |
| S036 | DMZ | otoperator | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S037 | DMZ | dmzadmin | P | 成功登入 | 成功登入 | 成功登入 |
| S038 | DMZ | dmzadmin | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S039 | IT | itadmin | P | 成功登入 | 成功登入 | 成功登入 |
| S040 | IT | itadmin | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S041 | Host | hostadmin | P -> P | 成功登入 | 成功登入 | 成功登入 |
| S042 | Host | hostadmin | P -> C | 第二 hop 拒絕 | 成功登入 | 成功登入 |
| S043 | Host | hostadmin | C -> P | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S044 | Host | hostadmin | C -> C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S045 | Host | auditor | P -> P | 成功登入 | 成功登入 | 成功登入 |
| S046 | Host | auditor | P -> C | 第二 hop 拒絕 | 成功登入 | 成功登入 |
| S047 | Host | auditor | C -> P | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S048 | Host | auditor | C -> C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S049 | OT | otadmin | P -> P | 成功登入 | 成功登入 | 成功登入 |
| S050 | OT | otadmin | P -> C | 第二 hop 拒絕 | 成功登入 | 成功登入 |
| S051 | OT | otadmin | C -> P | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S052 | OT | otadmin | C -> C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S053 | OT | otoperator | P -> P | 成功登入 | 成功登入 | 成功登入 |
| S054 | OT | otoperator | P -> C | 第二 hop 拒絕 | 成功登入 | 成功登入 |
| S055 | OT | otoperator | C -> P | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S056 | OT | otoperator | C -> C | 第一 hop 拒絕 | 成功登入 | 成功登入 |

## S057–S062：User2，DMZ／IT LDAP 第一 hop

條件：LDAPS 網路可達／密碼啟用。

| Case | 目標 | 帳號／第二 hop 帳號 | 驗證方法 | Restored | Provisioned | Commissioned |
|---|---|---|---|---|---|---|
| S057 | DMZ | hostadmin01 | LDAP | Live LDAP 未就緒 | Live LDAP 未就緒 | Live LDAP 登入成功 |
| S058 | DMZ | auditor01 | LDAP | Live LDAP 未就緒 | Live LDAP 未就緒 | Live LDAP 登入成功 |
| S059 | DMZ | otadmin01 | LDAP | Live LDAP 未就緒 | Live LDAP 未就緒 | Live LDAP 登入成功 |
| S060 | DMZ | otoperator01 | LDAP | Live LDAP 未就緒 | Live LDAP 未就緒 | Live LDAP 登入成功 |
| S061 | DMZ | dmzadmin01 | LDAP | Live LDAP 未就緒 | Live LDAP 未就緒 | Live LDAP 登入成功 |
| S062 | IT | itadmin01 | LDAP | Live LDAP 未就緒 | Live LDAP 未就緒 | Live LDAP 登入成功 |

## S063–S070：User2，同一 DMZ session 使用目標 User1

條件：保留 User2 DMZ session，目標使用 User1。

| Case | 目標 | 帳號／第二 hop 帳號 | 驗證方法 | Restored | Provisioned | Commissioned |
|---|---|---|---|---|---|---|
| S063 | Host | hostadmin01 -> hostadmin | LDAP -> P | Live LDAP 第一 hop 不可用 | Live LDAP 第一 hop 不可用 | 成功登入 |
| S064 | Host | hostadmin01 -> hostadmin | LDAP -> C | Live LDAP 第一 hop 不可用 | Live LDAP 第一 hop 不可用 | 成功登入 |
| S065 | Host | auditor01 -> auditor | LDAP -> P | Live LDAP 第一 hop 不可用 | Live LDAP 第一 hop 不可用 | 成功登入 |
| S066 | Host | auditor01 -> auditor | LDAP -> C | Live LDAP 第一 hop 不可用 | Live LDAP 第一 hop 不可用 | 成功登入 |
| S067 | OT | otadmin01 -> otadmin | LDAP -> P | Live LDAP 第一 hop 不可用 | Live LDAP 第一 hop 不可用 | 成功登入 |
| S068 | OT | otadmin01 -> otadmin | LDAP -> C | Live LDAP 第一 hop 不可用 | Live LDAP 第一 hop 不可用 | 成功登入 |
| S069 | OT | otoperator01 -> otoperator | LDAP -> P | Live LDAP 第一 hop 不可用 | Live LDAP 第一 hop 不可用 | 成功登入 |
| S070 | OT | otoperator01 -> otoperator | LDAP -> C | Live LDAP 第一 hop 不可用 | Live LDAP 第一 hop 不可用 | 成功登入 |

## S071–S076、S081–S086、S091–S096：DMZ／IT 密碼停用

條件：DMZ／IT local password 停用。

| Case | 目標 | 帳號／第二 hop 帳號 | 驗證方法 | Restored | Provisioned | Commissioned |
|---|---|---|---|---|---|---|
| S071 | DMZ | hostadmin | P | 第一 hop 拒絕 | 第一 hop 拒絕 | 第一 hop 拒絕 |
| S072 | DMZ | auditor | P | 第一 hop 拒絕 | 第一 hop 拒絕 | 第一 hop 拒絕 |
| S073 | DMZ | otadmin | P | 第一 hop 拒絕 | 第一 hop 拒絕 | 第一 hop 拒絕 |
| S074 | DMZ | otoperator | P | 第一 hop 拒絕 | 第一 hop 拒絕 | 第一 hop 拒絕 |
| S075 | DMZ | dmzadmin | P | 第一 hop 拒絕 | 第一 hop 拒絕 | 第一 hop 拒絕 |
| S076 | IT | itadmin | P | 第一 hop 拒絕 | 第一 hop 拒絕 | 第一 hop 拒絕 |
| S081 | DMZ | hostadmin | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S082 | DMZ | auditor | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S083 | DMZ | otadmin | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S084 | DMZ | otoperator | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S085 | DMZ | dmzadmin | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S086 | IT | itadmin | C | 第一 hop 拒絕 | 成功登入 | 成功登入 |
| S091 | DMZ | hostadmin01 | LDAP | Live LDAP 未就緒 | Live LDAP 未就緒 | Live LDAP 登入成功 |
| S092 | DMZ | auditor01 | LDAP | Live LDAP 未就緒 | Live LDAP 未就緒 | Live LDAP 登入成功 |
| S093 | DMZ | otadmin01 | LDAP | Live LDAP 未就緒 | Live LDAP 未就緒 | Live LDAP 登入成功 |
| S094 | DMZ | otoperator01 | LDAP | Live LDAP 未就緒 | Live LDAP 未就緒 | Live LDAP 登入成功 |
| S095 | DMZ | dmzadmin01 | LDAP | Live LDAP 未就緒 | Live LDAP 未就緒 | Live LDAP 登入成功 |
| S096 | IT | itadmin01 | LDAP | Live LDAP 未就緒 | Live LDAP 未就緒 | Live LDAP 登入成功 |

## S077–S080、S087–S090：Host／OT 密碼停用

條件：Host／OT local password 停用；DMZ 密碼啟用。

| Case | 目標 | 帳號／第二 hop 帳號 | 驗證方法 | Restored | Provisioned | Commissioned |
|---|---|---|---|---|---|---|
| S077 | Host | hostadmin | P -> P | 第二 hop 拒絕 | 第二 hop 拒絕 | 第二 hop 拒絕 |
| S078 | Host | auditor | P -> P | 第二 hop 拒絕 | 第二 hop 拒絕 | 第二 hop 拒絕 |
| S079 | OT | otadmin | P -> P | 第二 hop 拒絕 | 第二 hop 拒絕 | 第二 hop 拒絕 |
| S080 | OT | otoperator | P -> P | 第二 hop 拒絕 | 第二 hop 拒絕 | 第二 hop 拒絕 |
| S087 | Host | hostadmin | P -> C | 第二 hop 拒絕 | 成功登入 | 成功登入 |
| S088 | Host | auditor | P -> C | 第二 hop 拒絕 | 成功登入 | 成功登入 |
| S089 | OT | otadmin | P -> C | 第二 hop 拒絕 | 成功登入 | 成功登入 |
| S090 | OT | otoperator | P -> C | 第二 hop 拒絕 | 成功登入 | 成功登入 |

## 實測證據與判定

每個 case／stage 記錄實際結果、驗證方法、第一 hop／第二 hop、帳號、client source，以及失敗原因。預期拒絕與未測到目標必須分開；不可只用 PASS 掩蓋未執行的路徑。

成功的 Host／OT 第二 hop 必須同時取得：LAN client 的互動 session、返回原 DMZ prompt，以及目標 sshd 接受本地 User1 的紀錄。目標通常會看到 DMZ source 172.31.0.20；DMZ／IT 第一 hop 因 DUT SNAT 可能看到 172.31.0.1，因此另需 LAN client socket 證據。

User2 在 commissioned 的正向案例需證明 LDAPS 網路可達、DMZ／IT SSSD online、commissioned client identity 就緒，並核對 LDAP server bind 成功。登入成功本身不足以區分 live 與 cache。

檢查 SELinux AVC、sshd／SSSD journal、相關服務狀態。OpenSSH source-IP penalty 若因連續負向案例觸發，保留原始觀察，等待 penalty 到期後重測；不關閉 DUT 的安全設定。負向案例間隔 12 秒，暫時關閉可最多等待 20 秒後重試兩次。

## Side Effects & Caveats

- Restore 會清除 manufacturing／commissioned identity 並重啟 DUT；Provision／Commission 使用既有官方 operator flow。
- 測試只暫時調整 User1 password gate 與首次改密碼日期；不更改 password hash，結束後精確還原。兩項 fixture 均有 30 分鐘 recovery timer。
- LDAPS isolation 只針對設定的 server／TCP port，具有最多 10 分鐘 recovery timer；測試完成立即移除。
- User2 → User1 第二 hop 使用獨立目標 credentials；不增加 Host／OT LDAP 帳號，不開放 arbitrary forwarding。
- 目前 OT pin 修正使用 active runtime public host key，維持驗證與 fail-closed 行為；不取代 factory User-CA trust。
- SELinux permissive 下成功不代表整個系統已完成 enforcing-mode 驗證。

## 對應計畫與測試材料（本機工作區）

下列材料屬於獨立的 DUT implementation／verification 工作，未包含在此次 GitHub 文件上傳：

- 計畫：`docs/ssh-three-stage-real-lan-verification-20261218.md`
- DUT README：`tests/dut/user1-user2-ssh-auth/three-stage-real-lan-20261218/README.md`
- LAN login driver：`tests/dut/user1-user2-ssh-auth/T329_lan_transit_login.py`
- Password gate fixture：`tests/dut/user1-user2-ssh-auth/T331_password_gates.py`
- Stage controller：`tests/dut/user1-user2-ssh-auth/T332_stage_controller.py`
- Machine-readable matrix：`tests/dut/user1-user2-ssh-auth/three-stage-real-lan-20261218/planned-cases.json`
