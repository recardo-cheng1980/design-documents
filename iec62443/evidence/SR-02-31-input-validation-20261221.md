# SR-02-31 input-validation evidence — 2026-12-21

Register status: **未實施 Not applied**; implementation is partial.

Paired [ID58 v0.4 entry](../ID58_產品安全設計最佳做法清單_v0.4.md#sr-02-31).

## Confirmed controls

Ordinary Web requests have a 20 MiB cap: a header-only request declaring
20,971,520 bytes received 100 Continue, while 20,971,521 bytes received 413.
The current certificate API validates 64 KiB PEM content and filenames.
Ordinary restricted CLI commands have a 256-character bound; the separate
Host dmcli path has a 64 KiB bound. The two legacy upload CGI executables are
absent; independent LAN GET and oversized header-only POST requests returned
404. They are not active unlimited-upload endpoints.

## Confirmed gaps

| Deployed entry point | Input | Observed result |
|---|---|---|
| Email API | port `"587INVALID"` | Accepted as 587; `ok:true`; port write selected. |
| VLAN API | vlan_id `"10INVALID"` | Accepted as VLAN 10; add/set selected. |
| VLAN API | action `"INVALID"`, index 1, enable true | Falls through to update; `ok:true`; set selected. |
| Native dmcli | `dmcli eRT getvINVALID Device.DeviceInfo.Manufacturer` | Real binary reports Execution succeed and public value WNC. |

The Web cases executed the installed handlers in the DUT's actual JST engine
with authentication/CSRF and all exec, syscfg, data-model and file I/O mocked.
No Web setting was written. Range controls rejected Email port 65536 and VLAN
4095. The native CLI case was a real read-only query; `bogus` returned Syntax
error. Native exit status 1 occurs for both success and failure, so the textual
result was used. Conversion into a valid integer prevents downstream integer
validation from detecting the malformed original Web string.

## Verification coverage and limitations

The DUT inventory contained 132 JST files: 120 handler candidates and 12
helpers/includes. 131 matched current source byte-for-byte. Sixteen selected
installed-handler cases completed; 24 zone-parser boundary/allowlist checks
passed. Actual container SSH policies selected restricted session helpers and
disabled root login. Five selected deployed Web API paths returned 401 to an
independent LAN client without credentials.

All 120 handlers were not functionally exercised. A full configuration-restore
case at 10 MiB + 1 exceeded the 10-second diagnostic budget and received no
pass verdict. Mocked handler results do not prove production writes or an
authentication bypass. The confirmed gaps suffice to reject full Applied.

At 2026-12-21T07:34:49Z, WebUI, Host sshd and PandM services were active; no
JST diagnostics remained. The filtered recent kernel journal showed no matching
AVCs; SELinux was Permissive, so enforcing-mode operation is not established.

## Repeatable checks

1. Execute installed Web handlers in an isolated JST evaluation with every
   external operation replaced by a recorder. Submit the table's fixtures plus
   valid integers and out-of-range controls; compare responses and recorded
   operations. Do not send these cases to production write APIs.
2. Run the native dmcli Manufacturer query with getv, getvINVALID and bogus.
   Record the textual result and process exit; use public data only.
3. Extract the installed zone classify function and check 256/257 characters,
   unknown command/service, metacharacters and dmcli rejection with no helper
   invocation. Inspect live zone SSH settings inside the container.
4. Recheck missing CGI executables and header-only/GET 404 responses. Confirm
   the ordinary cap separately; never submit firmware/certificate bodies.
5. Check service health and recent AVCs without changing configuration or mode.

## Side Effects & Caveats

Only documentation and diagnostic records were changed. No firmware download,
mail, VLAN change, restore, production credential change, service restart,
Yocto build or flash was performed. HTTP/native CLI diagnostics can produce
normal request/audit logs. The original CGI and missing-CLI-limit reasons are
withdrawn; the existing status option is retained with the corrected reasons.
