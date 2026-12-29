# 商戶 API

購物網站的 HTTP API。請求與回應都是 UTF-8 的 JSON。

登入後，伺服器以 `JSESSIONID` cookie 記住身分。需要登入的端點沒有收到有效的 cookie 時回覆 `401`；身分不符（例如會員呼叫後台）時回覆 `403`。請求內容格式不正確時回覆 `400`。

**個資物件**（下文以 `Profile` 表示）

| 欄位 | 型別 | 限制 |
| --- | --- | --- |
| `name` | 字串 | 必填，最多 50 字 |
| `phone` | 字串 | 必填，最多 30 字 |
| `address` | 字串 | 必填，最多 200 字 |

## 公開端點

### `GET /api/products`

`200`：`[{"id": 1, "name": "保溫瓶", "price": 680}]`

### `POST /api/register`

請求：`{"username": "alice_1", "password": "至少 8 個字元", "profile": Profile}`

`username` 為 3 到 30 個英文字母、數字或底線；`password` 至少 8 個字元，且 UTF-8 編碼後不超過 72 個位元組。

- `201`：`{"id": 101}`
- `409`：帳號已存在

註冊後需要另外登入。

### `POST /api/login`

請求：`{"username": "alice_1", "password": "…"}`

- `204`：登入成功，回應設定 `JSESSIONID` cookie
- `401`：帳號或密碼錯誤

## 會員端點

### `GET /api/me`

`200`：`{"id": 101, "username": "alice_1", "profile": Profile}`

### `POST /api/orders`

請求：`{"productId": 1, "quantity": 2, "recipient": Profile}`

`quantity` 為 1 到 99。

- `201`：`{"id": 201}`
- `400`：商品不存在或欄位不正確

### `GET /api/orders?keyword=`

搜尋自己的訂單。`keyword` 比對商品名稱，省略時列出全部，新的在前。

`200`：`[{"id": 201, "product": "保溫瓶", "quantity": 2, "total": 1360, "status": "處理中", "createdAt": "2026-12-29T04:00:00Z"}]`

### `GET /api/orders/{id}`

`200`：與上面相同的欄位，另外加上 `"recipient": Profile`。

`404`：訂單不存在

### `POST /api/logout`

`204`：已登出。管理員也使用這個端點。

## 後台端點

### `POST /api/admin/login`

請求與回應和 `POST /api/login` 相同，但使用管理員帳號。

### `GET /api/admin/members`

`200`：`[{"id": 1, "username": "user001", "profile": Profile}]`

### `GET /api/admin/orders`

`200`：所有訂單，欄位與訂單明細相同，新的在前。
