# PR #543：HTTP fixture 的 capabilities 協定修正

## 結論與範圍

這是 a 類三份正式 census 採入後露出的 b 類真失敗。固定原 PR head `8f521106d7782731e9beff7fb9c03ffe2e7f0c62`，已重現原 2 項測試 1 過／1 失敗；先加命令序列斷言的 T 仍紅，再補 mock 的能力宣告後原 2 項全過。完整 `WorkspaceViewTransport` 類別 3 項也全過。

只修改 `tests/test_workspace_view_server.py`。產品 transport、原有 KILLER、1 MiB 上限、payload bytes、伺服器路徑、清理與 HTTP 回應斷言均保留。沒有提高時限、改 expected count、跳過測試或改正式收據。

13 張 PR 的兩份 source blob 都已逐張讀取；只有 #543 的 transport 會先呼叫 capabilities、但測具仍是舊版，因此此修正只落 #543，不傳播其他 12 張。具體 head／blob 見 `h543-http-scope-13-prs.json`。

## 原 CI 與根因

原自然 CI：[run 48049723539 / native (4/6) job 147419991683](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049723539/job/147419991683)。registry 已採入三份正式原件，native4 執行 61 套後，log L436 是：

```text
2026-12-08T11:42:51.7929674Z     - test_workspace_view_server.WorkspaceViewServer.test_two_routes_use_bounded_server_files_and_only_the_matching_command [failure] AssertionError: 0 != 1 : KILLER[view_http_route]
```

H1 的 `workspace_view_transport.file_request()` 在 read 路徑先取 `view-capabilities`，再發 `view-read <server-path>`。舊測具的 native callback 對任何輸入直接 split 成 kind、path，遇到只有一詞的 capabilities 丟 ValueError，產品按原規則回 INVALID，測具 paths 因此是 0。這不是產品生成路徑壞掉。

既有 H1 的 `WorkspaceViewTransport.capabilities()` 回覆 `workspace-view-capabilities/1`、內層 `workspace-view/1`、`maxHiddenRoots: 720`。P 使用同一格式與數值。T 精確要求 read 命令序列為 `[view-capabilities, view-read]`；pick 序列只許 `[view-pick]`，所以不會掩蓋多餘的讀取或錯誤路由。

## T → P 實跑

| 階段 | 測試範圍 | 結果 | 原始輸出 |
| --- | --- | --- | --- |
| baseline，原 head bytes | 原 HTTP suite 2 項 | 1 過、1 失敗、0 跳過；exit 1；0.186 秒 | `h543-http-baseline.log`／JSON |
| T，只加精確命令序列 | 同 2 項 | 1 過、1 失敗、0 跳過；exit 1；0.234 秒 | `h543-http-T.log`／JSON |
| P，補能力宣告 | 同 2 項 | 2 過、0 失敗、0 跳過；exit 0；0.172 秒 | `h543-http-P.log`／JSON |
| P 相關測試 | 完整 WorkspaceViewTransport 類別 3 項 | 3 過、0 失敗；exit 0；0.012 秒 | `h543-http-transport.log` |

T 的實際命令是 `['view-capabilities']`，明確少掉預期的第二個 `view-read`。P 並未拿掉原 `KILLER[view_http_route]`，而是使兩條路由都真正進入原 payload/path/cleanup 斷言。

命令如下；HTTP 使用原 registry runner，只另傳原生支援的 JSON／log 輸出參數。外層 timeout 保留原 registry 的 1200 秒；suite needs=[]，未使用另一分支的 native binary。

```sh
python3 -B tests/_unittest_runner.py tests/test_workspace_view_server.py --json-out /path/to/P.json --log /path/to/P.log
python3 -B -m unittest tests.test_workspace_view.WorkspaceViewTransport -v
```

## 來源身分與交付

| 來源 | Git blob |
| --- | --- |
| 原 HTTP fixture | `bcf29279a380c24af69300a0ca034cc9f3784ef7` |
| T，已親跑 | `ddf2f2bfd0b4f425a634884600031ae313a1e7f7` |
| P，已親跑 | `636144d13483a0a34555b6b4a42e21cc05b0e214` |
| H1 transport，未改 | `2932cc7a86ad0cd7e83bcb77d1c22af7f572825e` |
| 既有 transport suite，未改 | `e7806a6c6c3866ca95bd4f1363fa48a9ccd302aa` |

固定 head 的 128 份相依來源與靜態 fixture（11,299,983 bytes）從 GitHub 原件匯出，逐份核對 Git blob SHA。測後再次核對，唯一差異就是上述 HTTP fixture P；其餘 127 份保持原 SHA。原 fixture 也與 base main `16f64b652bf9100c8db1d563dbba5b1c7f42a459` 的舊版本相同，但 main transport 沒有 H1 capabilities 新協定，故修正在 #543 這個最低相符分支。

root 將在 `codex/claude/h1-capacity128-20261202-fix-20261209` 保留 T → P，P 同時承接共同歷史裁判修正。這份報告交付本機紅綠與來源證據；新分支不會自然觸發只對 PR／main push 的 Geometry Integration，所以不能宣稱原 claude PR 或整個 CI 已綠。沒有修改原 claude ref、開新 PR、合併、關 PR 或修改公理層。
