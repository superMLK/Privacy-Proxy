#!/bin/sh
# 第一次啟動時產生密碼、金鑰與假資料。已經存在的不會重新產生，所以可以重複執行。
set -eu
umask 077
APP=10001   # 商戶容器的使用者
PG=26       # 資料庫容器的使用者

random() { python3 -c 'import secrets; print(secrets.token_hex(24))'; }

for g in a b; do
  app=/out/$g-app db=/out/$g-db
  if [ ! -f "$app/spring.datasource.password" ]; then
    random > "$db/admin-password"
    random > "$db/shop-password"
    cp "$db/shop-password" "$app/spring.datasource.password"
  fi
  chown -R $PG:$PG "$db"
done

# B 的 KMS：主金鑰標記為不可讀取、不可匯出
if [ ! -f /out/b-app/merchant.kms.pin ]; then
  rm -rf /out/b-kms/*
  printf 'directories.tokendir = /run/kms\nobjectstore.backend = file\nlog.level = ERROR\n' > /out/b-app/softhsm2.conf
  sed 's#/run/kms#/out/b-kms#' /out/b-app/softhsm2.conf > /tmp/softhsm2.conf
  export SOFTHSM2_CONF=/tmp/softhsm2.conf
  PIN=$(random)
  softhsm2-util --init-token --free --label merchant --pin "$PIN" --so-pin "$(random)" >/dev/null
  pkcs11-tool --module /usr/lib/softhsm/libsofthsm2.so --token-label merchant --login --pin "$PIN" \
    --keygen --key-type AES:32 --label master --id 01 --sensitive >/dev/null
  printf %s "$PIN" > /out/b-app/merchant.kms.pin
fi
chown -R $APP:$APP /out/a-app /out/b-app /out/b-kms
chown $PG:$PG /out/b-tde

if [ ! -f /out/seed/seed.json ]; then
  python3 /init/seed.py "${SEED:-demo}" > /out/seed/seed.json
fi
chown -R $APP:$APP /out/seed
echo "初始化完成"
