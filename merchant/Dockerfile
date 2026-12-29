FROM eclipse-temurin:21-jdk-noble@sha256:94b1944cddd1829ecf6adec6f7b0dd9eb8727320d91309cf053ee9429baf5630 AS build
WORKDIR /src
COPY gradlew settings.gradle build.gradle ./
COPY gradle gradle
RUN --mount=type=cache,target=/root/.gradle ./gradlew --no-daemon -q dependencies >/dev/null
COPY src src
RUN --mount=type=cache,target=/root/.gradle ./gradlew --no-daemon -q build testLibs

FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS runtime
# 套件來源固定在同一天的 Debian 快照，由 apt 驗證 Debian 的簽章
RUN S=http://snapshot.debian.org/archive P=20261228T000000Z \
 && rm -f /etc/apt/sources.list.d/* \
 && printf 'deb [check-valid-until=no] %s trixie main\ndeb [check-valid-until=no] %s trixie-security main\n' \
      "$S/debian/$P" "$S/debian-security/$P" > /etc/apt/sources.list \
 && apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends openjdk-21-jre-headless softhsm2 >/dev/null \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin shop
COPY --from=build /src/build/libs/merchant.jar /app/merchant.jar
ENV SOFTHSM2_CONF=/run/merchant/softhsm2.conf
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=60", "-Djava.io.tmpdir=/tmp", "-jar", "/app/merchant.jar"]

FROM runtime AS kms-test
COPY --from=build /src/build/classes /t/classes
COPY --from=build /src/build/test-libs /t/libs
ENTRYPOINT ["java", "-cp", "/t/classes/java/main:/t/classes/java/test:/t/libs/*", "org.junit.platform.console.ConsoleLauncher", "execute", "--scan-classpath", "/t/classes/java/test", "--include-tag", "kms", "--fail-if-no-tests", "--disable-banner"]

FROM runtime
