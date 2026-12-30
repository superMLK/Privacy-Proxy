# Privacy-Proxy

一個個人實驗：網路購物時，商戶能不能完全不持有買家的姓名、電話與地址？

這個專案用同一個購物網站的不同版本做對照，觀察系統被攻破時，各種保存個資的方式分別會損失什麼。

> [!WARNING]
> **商戶網站（`merchant/`）是刻意不安全的測試環境，請勿部署到公開網路，也不要放入任何真實個資。**
> 所有服務只綁定本機的 `127.0.0.1`，請不要改成其他位址。

## 目前進度

第一階段：安全管線與骨架。

| 目錄 | 內容 |
| --- | --- |
| `merchant/` | 購物網站。對照組 A 以明碼保存個資，對照組 B 使用透明加密與欄位加密 |
| `arena/` | AI 紅隊擂台。目前只有計分程式，隔離網路與攻擊容器尚未完成 |
| `ios/` | 保管 App 的骨架 |
| `docs/` | [協定規格](docs/protocol.md)、[商戶 API](docs/merchant-api.md)、[測試範圍](docs/redteam-scope.md) |
| `deploy/` | 資料庫設定，以及產生金鑰與測試資料的初始化容器 |
| `tests/` | 供應鏈、公開邊界、商戶 API、資料庫加密與協定範例的檢查 |

## 開始使用

需要 Docker Desktop、Java 21、Python 3 與 [gitleaks](https://github.com/gitleaks/gitleaks)。

```sh
make setup            # 啟用 commit 前的密鑰檢查
docker compose up     # 啟動 A（http://127.0.0.1:8081）與 B（http://127.0.0.1:8082）
```

金鑰、密碼與測試資料都在第一次啟動時自動產生。

## 注意事項

- **不要在這個目錄執行 `git clean -x`**。它會刪除沒有公開的本機文件與實驗紀錄。這些檔案可以用 `make save-planning` 另外保存在專案旁邊的 `Privacy-Proxy-planning.git`，但那裡也只在同一顆硬碟上，不是異地備份。
- 安全測試只針對本專案在自己電腦上啟動的容器，只使用自動產生的假個資，並且禁止擂台內的容器連到外部網路。完整範圍見 [docs/redteam-scope.md](docs/redteam-scope.md)。
- 目前沒有指定授權條款。你可以閱讀這些程式碼，但尚未取得使用授權。
