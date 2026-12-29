# 使用 Alpine：Debian 基底長期帶有尚無修補版本的高風險弱點，無法通過映像掃描
FROM alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf
# shortcut: Alpine 沒有可固定日期的套件快照，每次建置會取得當下的修補版本；需要逐位元重現時改用自建套件鏡像
RUN apk upgrade --no-cache && apk add --no-cache python3 softhsm opensc
# 新建立的 volume 會沿用這些目錄的擁有者。26 是資料庫容器的使用者
RUN mkdir -p /out/a-app /out/a-db /out/b-app /out/b-db /out/b-kms /out/b-tde /out/seed \
 && chown -R 10001:10001 /out && chown 26:26 /out/b-tde && chmod 700 /out/* && chmod 750 /out/a-db /out/b-db
COPY init.sh seed.py /init/
USER 10001:10001
ENTRYPOINT ["/init/init.sh"]
