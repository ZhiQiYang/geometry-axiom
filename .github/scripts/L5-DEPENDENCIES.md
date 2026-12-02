# L5 準備容器的可重現來源

本文件屬 PR #541 權限補強，不是正式 runner 建置成功紀錄。
本機沒有 Docker；以下來源與控制流程已查證，真 pull/build/run 仍待正式執行環境驗收。

## 固定內容

| 項目 | 固定值與來源 |
|---|---|
| Ubuntu 基礎映像 | `docker.io/library/ubuntu:24.04@sha256:9a04f13b3f80ef056361e30868593b1cfd2279fe19e4081cb93a90bf56819d6a`，linux/amd64 manifest。 |
| 映像查證來源 | Docker Official Images 的 [repo-info 固定提交](https://github.com/docker-library/repo-info/blob/f2ee4b56604253d0d8c260875333a118a232aa05/repos/ubuntu/remote/24.04.md)，2026-12-02 查讀；不要改用可移動 tag 代替 digest。 |
| APT 全部索引 | `http://snapshot.ubuntu.com/ubuntu/20261120T000000Z/`，僅 noble、noble-updates、noble-security；僅 main、universe、amd64。 |
| 索引 bytes | `l5-preparation-releases.sha256` 固定三個 InRelease。建置時先由 APT 驗簽章，再比對這份 lock；比對成功前不做版本解析或套件安裝。 |
| 簽章來源 | 固定基礎映像的 `/usr/share/keyrings/ubuntu-archive-keyring.gpg`。APT 保留索引與套件雜湊驗證；沒有 `trusted=yes` 或 `--allow-unauthenticated`。 |
| 直接安裝項目 | python3、git、build-essential、nodejs、ca-certificates。從精確鎖定的索引讀 Candidate，產出 `package=version`；空值、`(none)`、不合法版本或安裝錯誤均停止。 |
| 間接相依套件 | 基礎映像已固定；新增相依套件也只能從同一份已鎖定索引解析，沒有一般 archive/security 來源可退回。 |
| 實際安裝表 | 映像內 `/usr/local/share/l5-preparation/direct.lock` 與 `installed.lock` 保存直接及全部已安裝版本。它們是建置輸出；事前信任錨是映像 digest 與已提交的 InRelease lock，不是這兩個事後報表。 |

Canonical 的[快照服務說明](https://snapshot.ubuntu.com/)定義指定時間點的 archive 視圖。
本片直接將時間點寫入唯一來源 URL，先移除基礎映像所有既有 APT 來源，另把該日期的
InRelease bytes 綁定到已提交雜湊。HTTP 運輸不代替真實性檢查：可信根是固定映像內的
Ubuntu 簽章金鑰，並加上預先核過的精確索引雜湊；APT 由索引雜湊一路驗到下載套件。

以下原件於 2026-12-02 由 HTTPS 讀取並在本機實算 SHA-256，完整原件另附交付證據封包：

| InRelease 原件 | SHA-256 |
|---|---|
| [noble](https://snapshot.ubuntu.com/ubuntu/20261120T000000Z/dists/noble/InRelease) | `cdb2f31d809f589719a53c6ad15f255b27569c4059542ada282aaa21b8e164b0` |
| [noble-updates](https://snapshot.ubuntu.com/ubuntu/20261120T000000Z/dists/noble-updates/InRelease) | `46d240b50f6c350d1b97d304cc21f876955a36581f55759f46bf2020043e4bb2` |
| [noble-security](https://snapshot.ubuntu.com/ubuntu/20261120T000000Z/dists/noble-security/InRelease) | `0d777c6c7bb89cc628003530f84caabca7ac60dfa9c7ca937e5d8e813457c2fe` |

## 正式環境仍須執行的驗收

下列命令只建置與讀取版本表，不帶 GitHub token、不發布分支。本次沒有執行它們。

```sh
docker build --pull --no-cache --platform linux/amd64 -t geometry-l5-prep \
  -f .github/scripts/l5-preparation.Dockerfile .github/scripts
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges \
  --user 65534:65534 --read-only --entrypoint cat geometry-l5-prep \
  /usr/local/share/l5-preparation/direct.lock /usr/local/share/l5-preparation/installed.lock
```

接著用 workflow 本身完整的唯讀 mount／限制參數跑 `mode=report,publish=false`，
核對容器看不到權杖、不能寫 trusted/inputs、不能連外、只能寫 output/scratch。
未核可的寫入工作不得為了驗收而啟用；真 ref API 負控制應由核可後的獨立合成 repository 承接。
固定版本仍需維護；升級映像或快照須另交來源變更、更新已核原件 lock、重建版本表並重跑驗收，
不能以可移動 tag、build argument 或未審閱來源繞過固定值。

## 本機回歸與具名撤回

```sh
python3 -B .github/scripts/test_l5_permissions_hardening.py
python3 -B .github/scripts/l5_permissions_withdrawal.py --output /tmp/l5-permissions-withdrawals
```

APT 測試執行真安裝 shell，使用本機假的 apt/dpkg 與真 SHA-256 核對，驗版本參數、
索引替換拒絕、失敗停止與版本表。Git 測試使用真合成 repository 與本機 Git，
執行 prepare、獨立重播、API 物件重建及最後 ref 競態正反控制。
它們不能宣稱驗過 Docker 引擎或 GitHub 伺服器的實際執行效果。
