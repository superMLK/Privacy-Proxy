#!/bin/bash
# 建立商戶使用的帳號與資料庫。商戶帳號不是超級使用者。
set -euo pipefail
if [ "${TDE:-off}" = on ]; then
  psql -v ON_ERROR_STOP=1 -U postgres -d template1 <<'SQL'
create extension pg_tde;
SQL
  psql -v ON_ERROR_STOP=1 -U postgres <<'SQL'
create extension pg_tde;
select pg_tde_add_global_key_provider_file('files', '/tde/keys.per');
select pg_tde_create_key_using_global_key_provider('main', 'files');
select pg_tde_set_default_key_using_global_key_provider('main', 'files');
select pg_tde_set_server_key_using_global_key_provider('main', 'files');
alter system set default_table_access_method = 'tde_heap';
alter system set pg_tde.enforce_encryption = on;
alter system set pg_tde.wal_encrypt = on;
SQL
fi
psql -v ON_ERROR_STOP=1 -U postgres -v pw="$(cat /run/db/shop-password)" <<'SQL'
create role shop login password :'pw';
create database shop owner shop;
SQL
