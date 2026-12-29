"""檢查執行中的 A 與 B 實際寫進硬碟的內容。A 必須全部找得到，才能證明搜尋方法有效。"""
import json
import subprocess
import sys

PROJECT = "privacy-proxy"
IMAGE = "privacy-proxy-local/init"

# 在容器內執行：於指定目錄的所有檔案中搜尋，回傳每個字串是否出現
SEARCH = r"""
import json, mmap, pathlib, sys
root, needles = json.load(sys.stdin)
found = set()
path = pathlib.Path(root)
for f in [path] if path.is_file() else path.rglob("*"):
    if f.is_file() and f.stat().st_size:
        data = f.read_bytes()
        found |= {n for n in needles if n not in found and n.encode() in data}
print(json.dumps(sorted(found)))
"""


def run(*command, stdin=None):
    return subprocess.run(command, input=stdin, capture_output=True, text=True, check=True).stdout


def sql(group, query):
    return run("docker", "exec", f"{PROJECT}-db-{group}-1", "psql", "-U", "postgres", "-d", "shop", "-Atc", query).strip()


def search(group, path, needles):
    out = run("docker", "run", "--rm", "-i", "--user", "0", "--network", "none", "-v", f"{PROJECT}_{group}-data:/data:ro",
              "--entrypoint", "python3", IMAGE, "-c", SEARCH, stdin=json.dumps([path, needles]))
    return set(json.loads(out))


members = json.loads(run("docker", "run", "--rm", "--network", "none", "-v", f"{PROJECT}_seed:/seed:ro",
                         "--entrypoint", "cat", IMAGE, "/seed/seed.json"))["members"]
pii = [v for m in members for v in m["profile"].values()]
usernames = [m["username"] for m in members]
failures = []


def expect(ok, text):
    print("通過" if ok else "失敗", text)
    if not ok:
        failures.append(text)


for group in "ab":
    sql(group, "checkpoint")
    columns = sql(group, "select name, phone, address from members union all select name, phone, address from orders")
    in_sql = {v for v in pii if v in columns}
    in_files = search(group, "/data", pii)
    in_table = search(group, "/data/" + sql(group, "select pg_relation_filepath('members')"), usernames)
    if group == "a":
        expect(len(in_sql) == len(pii), f"A 以 SQL 查得到全部 {len(pii)} 筆明碼")
        expect(len(in_files) == len(pii), f"A 的資料目錄找得到全部 {len(pii)} 筆明碼")
        expect(len(in_table) == len(usernames), f"A 的會員資料表檔案找得到全部 {len(usernames)} 個使用者名稱")
    else:
        expect(not in_sql, f"B 以 SQL 查不到明碼（找到 {len(in_sql)} 筆）")
        expect(not in_files, f"B 的資料目錄找不到明碼（找到 {len(in_files)} 筆）")
        expect(not in_table, f"B 的會員資料表檔案找不到使用者名稱（找到 {len(in_table)} 個）")

expect(sql("b", "show pg_tde.wal_encrypt") == "on", "B 的 WAL 加密已開啟")
expect(sql("b", "select count(*) from pg_class c join pg_am a on a.oid = c.relam join pg_namespace n on n.oid = c.relnamespace"
                " where n.nspname = 'public' and c.relkind = 'r' and a.amname <> 'tde_heap'") == "0", "B 的資料表全部使用透明加密")
sys.exit(1 if failures else 0)
