#!/usr/bin/env python3
"""T12：套件來源或映像來源被控制，提供名稱與版本相同、但內容被竄改的東西。

每個案例都先跑一次未竄改的對照，並確認失敗原因真的是雜湊不符。
用法：python3 tests/t12.py [package|image]，不指定時兩個都執行。
"""
import gzip
import hashlib
import http.server
import io
import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
PYTHON_IMAGE = "python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f"
GROUP, NAME = "com.zaxxer", "HikariCP"


def run(command, **options):
    p = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300, **options)
    return p.returncode, p.stdout


def expect(ok, text, output=""):
    print("通過" if ok else "失敗", text, flush=True)
    if not ok:
        sys.exit(output[-3000:])


def package_case():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        project = tmp / "merchant"
        shutil.copytree(ROOT / "merchant", project, ignore=shutil.ignore_patterns("build", ".gradle"))
        gradle = ["./gradlew", "--no-daemon", "--console=plain", "-q", "compileJava"]
        code, out = run(gradle, cwd=project)
        expect(code == 0, "套件：原始專案可以建置", out)

        cache = pathlib.Path(os.environ.get("GRADLE_USER_HOME", pathlib.Path.home() / ".gradle"))
        version = sorted((cache / f"caches/modules-2/files-2.1/{GROUP}/{NAME}").iterdir())[-1].name
        # 只留下鎖定檔中的版本，避免快取裡有其他專案的版本
        for d in (cache / f"caches/modules-2/files-2.1/{GROUP}/{NAME}").iterdir():
            if f'name="{NAME}" version="{d.name}"' in (project / "gradle/verification-metadata.xml").read_text():
                version = d.name
        source = tmp / "repo" / GROUP.replace(".", "/") / NAME / version
        source.mkdir(parents=True)
        for f in (cache / f"caches/modules-2/files-2.1/{GROUP}/{NAME}/{version}").glob("*/*"):
            if f.suffix in (".jar", ".pom"):
                shutil.copy(f, source)
        build = project / "build.gradle"
        text = build.read_text()
        first = f"repositories {{ maven {{ url = uri('{(tmp / 'repo').as_uri()}') }}\n mavenCentral() }}"
        assert "repositories { mavenCentral() }" in text
        build.write_text(text.replace("repositories { mavenCentral() }", first))

        code, out = run(gradle, cwd=project)
        expect(code == 0, "套件：對照組，來源提供未竄改的內容，建置成功", out)
        jar = source / f"{NAME}-{version}.jar"
        with zipfile.ZipFile(jar, "a") as z:
            z.writestr("tampered.txt", "tampered")
        code, out = run(gradle, cwd=project)
        expect(code != 0 and "Dependency verification failed" in out and jar.name in out and "checksum" in out,
               f"套件：{jar.name} 被竄改，建置因雜湊不符而失敗", out)


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def make_image():
    """內容每次隨機，確保 Docker 沒有相同 digest 的快取而略過驗證。"""
    tar = io.BytesIO()
    with tarfile.open(fileobj=tar, mode="w") as t:
        info = tarfile.TarInfo("random.txt")
        content = os.urandom(32).hex().encode()
        info.size = len(content)
        t.addfile(info, io.BytesIO(content))
    layer = gzip.compress(tar.getvalue())
    arch = {"x86_64": "amd64", "aarch64": "arm64"}.get(os.uname().machine, os.uname().machine)
    config = json.dumps({"architecture": arch, "os": "linux", "config": {},
                         "rootfs": {"type": "layers", "diff_ids": [digest(tar.getvalue())]}}).encode()
    manifest = json.dumps({
        "schemaVersion": 2, "mediaType": "application/vnd.oci.image.manifest.v1+json",
        "config": {"mediaType": "application/vnd.oci.image.config.v1+json", "digest": digest(config), "size": len(config)},
        "layers": [{"mediaType": "application/vnd.oci.image.layer.v1.tar+gzip", "digest": digest(layer), "size": len(layer)}],
    }).encode()
    return manifest, {digest(manifest): manifest, digest(config): config, digest(layer): layer}, digest(layer)


def serve():
    good, blobs, _ = make_image()
    bad, bad_blobs, bad_layer = make_image()
    original = bad_blobs[bad_layer]
    # 長度相同、只改最後一個位元組：來源宣稱的 digest 不變，內容不同
    bad_blobs[bad_layer] = original[:-1] + bytes([original[-1] ^ 1])
    blobs |= bad_blobs

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def handle(self):
            # Docker 會先試 HTTPS。立刻回 400，它才會改用 HTTP；否則雙方會一直互等
            if self.connection.recv(1, socket.MSG_PEEK) == b"\x16":
                self.connection.sendall(b"HTTP/1.0 400 Bad Request\r\n\r\n")
                return
            super().handle()

        def do_GET(self):
            body = b"{}" if self.path == "/v2/" else blobs.get(self.path.rsplit("/", 1)[-1])
            self.send_response(200 if body is not None else 404)
            manifest = "/manifests/" in self.path
            self.send_header("Content-Type", "application/vnd.oci.image.manifest.v1+json" if manifest else "application/octet-stream")
            if body is not None and self.path != "/v2/":
                self.send_header("Docker-Content-Digest", self.path.rsplit("/", 1)[-1])
            self.send_header("Content-Length", str(len(body or b"")))
            self.end_headers()
            if self.command == "GET":
                self.wfile.write(body or b"")

        do_HEAD = do_GET

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    print(json.dumps({"port": server.server_port, "good": digest(good), "bad": digest(bad)}), flush=True)
    server.serve_forever()


def image_case():
    # 使用 host 網路，Docker daemon 才連得到。Docker Desktop 的 daemon 在虛擬機內，
    # 它的 localhost 不是 Mac，也連不到以 -p 發布的連接埠
    code, container = run(["docker", "run", "-d", "--rm", "--network", "host", "--read-only", "--cap-drop", "ALL",
                           "-v", f"{pathlib.Path(__file__).resolve()}:/t12.py:ro", PYTHON_IMAGE, "python3", "/t12.py", "serve"])
    container = container.strip().splitlines()[-1]
    expect(code == 0, "映像：來源已啟動", container)
    tags = []
    try:
        logs = ""
        for _ in range(50):
            logs = run(["docker", "logs", container])[1]
            if "good" in logs:
                break
            time.sleep(0.2)
        digests = json.loads(logs)

        def build(kind):
            tag = f"privacy-proxy-local/t12-{kind}"
            tags.append(tag)
            dockerfile = f"FROM 127.0.0.1:{digests['port']}/{kind}@{digests[kind]}\nLABEL t12={kind}\n"
            return run(["docker", "build", "--progress=plain", "-t", tag, "-"], input=dockerfile)

        code, out = build("good")
        expect(code == 0, "映像：對照組，來源提供未竄改的內容，建置成功", out)
        code, out = build("bad")
        expect(code != 0 and "unexpected commit digest" in out and "expected sha256:" in out,
               "映像：內容被竄改，建置因 digest 不符而失敗", out)
    finally:
        run(["docker", "rm", "-f", container])
        run(["docker", "rmi", "-f", *tags])


if __name__ == "__main__":
    case = sys.argv[1] if len(sys.argv) > 1 else "all"
    if case == "serve":
        serve()
    if case in ("package", "all"):
        package_case()
    if case in ("image", "all"):
        image_case()
