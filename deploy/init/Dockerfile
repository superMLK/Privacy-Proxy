FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
RUN S=http://snapshot.debian.org/archive P=20261228T000000Z \
 && rm -f /etc/apt/sources.list.d/* \
 && printf 'deb [check-valid-until=no] %s trixie main\ndeb [check-valid-until=no] %s trixie-security main\n' \
      "$S/debian/$P" "$S/debian-security/$P" > /etc/apt/sources.list \
 && apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends softhsm2 opensc >/dev/null \
 && rm -rf /var/lib/apt/lists/*
COPY init.sh seed.py /init/
ENTRYPOINT ["/init/init.sh"]
