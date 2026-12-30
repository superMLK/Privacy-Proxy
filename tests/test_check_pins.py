"""tests/check_pins.py 的單元測試。"""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = str(Path(__file__).resolve().parent / "check_pins.py")
SHA256_OK = "a" * 64
SHA1_OK = "b" * 40


def _init_repo_and_add(root: Path, files: dict[str, str]) -> None:
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)


def _run_check(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, SCRIPT, str(root)],
        capture_output=True,
        text=True,
        check=False,
    )


class TestCheckPins(unittest.TestCase):
    def test_dockerfile_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo_and_add(
                root,
                {
                    "Dockerfile": (
                        f"# syntax=docker/dockerfile:1@sha256:{SHA256_OK}\n"
                        f"FROM --platform=linux/amd64 alpine:3.20@sha256:{SHA256_OK} AS Builder\n"
                        "# FROM alpine:latest\n"
                        "FROM builder\n"
                        "COPY --from=BUILDER /app /app\n"
                        "COPY --from=0 /etc/hosts /tmp/hosts\n"
                        "RUN --mount=type=bind,from=builder,target=/src ls /src\n"
                        "FROM scratch\n"
                    ),
                    "Dockerfile.dev": f"FROM busybox@sha256:{SHA256_OK}\n",
                    "app.Dockerfile": f"FROM python:3.12@sha256:{SHA256_OK}\n",
                },
            )
            proc = _run_check(root)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("3 個檔案", proc.stdout)

    def test_dockerfile_invalid_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo_and_add(
                root,
                {
                    "Dockerfile": (
                        "# syntax=docker/dockerfile:1\n"
                        "FROM --platform=linux/amd64 python:3.12\n"
                        "FROM ${BASE}\n"
                        "COPY --from=nginx:1.25 /etc/nginx /etc/nginx\n"
                        "RUN --mount=type=bind,from=alpine:3.20,target=/mnt ls\n"
                        "FROM selfref AS selfref\n"
                    )
                },
            )
            proc = _run_check(root)
            self.assertEqual(proc.returncode, 1)
            lines = proc.stdout.strip().splitlines()
            self.assertEqual(len(lines), 6, proc.stdout)
            for idx in range(1, 7):
                self.assertTrue(
                    any(line.startswith(f"Dockerfile:{idx}: ") for line in lines),
                    f"缺少第 {idx} 行錯誤：{lines}",
                )

    def test_yaml_image_and_container_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo_and_add(
                root,
                {
                    "docker-compose.yml": (
                        "services:\n"
                        "  local:\n"
                        "    image: privacy-proxy-local/app:dev # 自行建置\n"
                        "  pinned:\n"
                        f'    image: "ghcr.io/org/svc@sha256:{SHA256_OK}" # pinned\n'
                        "  list:\n"
                        f"    - image: 'nginx@sha256:{SHA256_OK}'\n"
                        "  nested:\n"
                        "    container:\n"
                        f"      image: redis@sha256:{SHA256_OK}\n"
                        "  direct:\n"
                        f"    container: node@sha256:{SHA256_OK}\n"
                    )
                },
            )
            proc = _run_check(root)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_yaml_image_and_container_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo_and_add(
                root,
                {
                    "deploy.yaml": (
                        "services:\n"
                        "  a:\n"
                        '    image: "nginx:1.25" # unpinned\n'
                        "  b:\n"
                        "    - image: ghcr.io/org/app:${TAG}\n"
                        "  c:\n"
                        "    container: node:20\n"
                        "  # image: ignored:latest\n"
                    )
                },
            )
            proc = _run_check(root)
            self.assertEqual(proc.returncode, 1)
            lines = proc.stdout.strip().splitlines()
            self.assertEqual(len(lines), 3, proc.stdout)
            self.assertTrue(lines[0].startswith("deploy.yaml:3: "))
            self.assertTrue(lines[1].startswith("deploy.yaml:5: "))
            self.assertTrue(lines[2].startswith("deploy.yaml:7: "))

    def test_long_invalid_action_is_rejected_quickly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo_and_add(root, {".github/workflows/a.yml": "steps:\n  - uses: a/b" + "/!" * 40 + "\n"})
            proc = subprocess.run([sys.executable, SCRIPT, str(root)], capture_output=True, text=True, timeout=10)
            self.assertEqual(proc.returncode, 1)
            self.assertIn("a.yml:2", proc.stdout)

    def test_github_uses_valid_and_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo_and_add(
                root,
                {
                    ".github/workflows/ci.yml": (
                        "steps:\n"
                        f"  - uses: actions/checkout@{SHA1_OK}\n"
                        f"  - uses: github/codeql-action/init@{SHA1_OK}\n"
                        "  - uses: ./.github/actions/local\n"
                        f"  - uses: docker://alpine@sha256:{SHA256_OK}\n"
                    ),
                    ".github/workflows/bad.yaml": (
                        "steps:\n"
                        "  - uses: actions/checkout@v4\n"
                        "  - uses: docker://alpine:3.20\n"
                        "  - uses: actions/setup-python@abc123\n"
                    ),
                },
            )
            proc = _run_check(root)
            self.assertEqual(proc.returncode, 1)
            lines = proc.stdout.strip().splitlines()
            self.assertEqual(len(lines), 3, proc.stdout)
            self.assertTrue(lines[0].startswith(".github/workflows/bad.yaml:2: "))
            self.assertTrue(lines[1].startswith(".github/workflows/bad.yaml:3: "))
            self.assertTrue(lines[2].startswith(".github/workflows/bad.yaml:4: "))

    def test_var_image_rules_and_exclusions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo_and_add(
                root,
                {
                    "Makefile": (
                        f"GOOD_IMAGE := alpine@sha256:{SHA256_OK}\n"
                        "LOCAL_IMAGE ?= privacy-proxy-local/tool:latest\n"
                        "REF_IMAGE = $(GOOD_IMAGE)\n"
                        "BAD_IMAGE = nginx:1.25\n"
                    ),
                    "cfg.py": (
                        "ENV_IMAGE = os.getenv('IMG')\n"
                        "CALL_IMAGE = (get_img())\n"
                        "COPY_IMAGE = OTHER_IMAGE\n"
                        'BAD_PY_IMAGE = "redis:7"\n'
                    ),
                    "vars.yaml": (
                        f"OK_IMAGE: busybox@sha256:{SHA256_OK}\n"
                        "BAD_YAML_IMAGE: ubuntu:24.04\n"
                    ),
                    "README.md": "DOC_IMAGE = nginx:latest\n",
                    "tests/test_check_pins.py": "TEST_IMAGE = nginx:latest\n",
                },
            )
            proc = _run_check(root)
            self.assertEqual(proc.returncode, 1)
            lines = proc.stdout.strip().splitlines()
            self.assertEqual(len(lines), 3, proc.stdout)
            self.assertTrue(lines[0].startswith("Makefile:4: "))
            self.assertTrue(lines[1].startswith("cfg.py:4: "))
            self.assertTrue(lines[2].startswith("vars.yaml:2: "))

    def test_flow_mapping_and_quoted_keys(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo_and_add(root, {
                "compose.yaml": f"services:\n  a: {{image: evil:1, init: true}}\n  b: {{image: x@sha256:{SHA256_OK}}}\n",
                ".github/workflows/a.yml": f"steps:\n  - \"uses\": evil/x@v1\n  - {{uses: a/b@{SHA1_OK}}}\n",
            })
            proc = _run_check(root)
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(2, len(proc.stdout.splitlines()), proc.stdout)
            self.assertIn("compose.yaml:2:", proc.stdout)
            self.assertIn(".github/workflows/a.yml:2:", proc.stdout)

    def test_every_key_on_one_line_is_checked(self) -> None:
        ok = f"alpine@sha256:{SHA256_OK}"
        workflow = [
            f"- {{image: {ok}, uses: actions/checkout@v4}}",
            f"- {{uses: actions/checkout@v4, image: {ok}}}",
            f"- {{image: {ok}, container: evil:1}}",
            f"- {{container: evil:1, image: {ok}}}",
            f'- {{"image": {ok}, "container": evil:1}}',
            f"- {{'uses': evil/x@v1, 'container': {ok}}}",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo_and_add(root, {
                ".github/workflows/t.yml": "\n".join(workflow) + "\n",
                "compose.yaml": (
                    f"a: {{image: {ok}, image: evil:1}}\n"
                    "b: {image: evil:1, container: evil:2, image: evil:3}\n"
                ),
            })
            proc = _run_check(root)
            self.assertEqual(proc.returncode, 1)
            found = [line.split(": ", 1)[0] for line in proc.stdout.splitlines()]
            expected = [f".github/workflows/t.yml:{n}" for n in range(1, len(workflow) + 1)]
            expected += ["compose.yaml:1"] + ["compose.yaml:2"] * 3
            self.assertEqual(found, expected, proc.stdout)

    def test_dash_key_inside_text_value_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo_and_add(root, {
                ".github/workflows/t.yml": "- run: echo - uses: foo/bar@v1\n- run: echo - image: evil:1\n",
            })
            proc = _run_check(root)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_dash_key_at_structural_position_is_checked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo_and_add(root, {
                ".github/workflows/t.yml": (
                    "\ufeff- uses: a/b@v1\n"
                    "- - uses: a/b@v1\n"
                    ": - uses: a/b@v1\n"
                    "--- - uses: a/b@v1\n"
                    "x: {y: 1, - uses: a/b@v1}\n"
                ),
            })
            proc = _run_check(root)
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(5, len(proc.stdout.splitlines()), proc.stdout)

    def test_quoted_value_cannot_borrow_digest_from_later_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo_and_add(root, {
                "compose.yaml": f'a: {{image: "evil:1", name: "x@sha256:{SHA256_OK}"\n}}\n',
            })
            proc = _run_check(root)
            self.assertEqual(proc.returncode, 1, proc.stdout)
            self.assertIn("compose.yaml:1:", proc.stdout)

    def test_line_with_many_keys_is_checked_quickly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo_and_add(root, {"compose.yaml": "a: {" + 'image: "x", ' * 20000 + "}\n"})
            proc = subprocess.run([sys.executable, SCRIPT, str(root)], capture_output=True, text=True, timeout=10)
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(20000, len(proc.stdout.splitlines()))

    def test_quoted_refs_and_comment_text_are_accepted(self) -> None:
        ok = f"alpine@sha256:{SHA256_OK}"
        action = f"a/b@{SHA1_OK}"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo_and_add(root, {
                ".github/workflows/t.yml": (
                    f'- {{image: "{ok}"}}\n'
                    f"- {{image: {ok}, container: '{ok}'}}\n"
                    f'- {{"image": "{ok}", uses: "{action}"}}\n'
                    f'- container: {{image: "{ok}"}} # c\n'
                    f"- image: {ok} # 舊版, image: nginx\n"
                    f"- uses: {action} # 原為 {{uses: a/b@v4}}\n"
                ),
            })
            proc = _run_check(root)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_hash_that_may_not_be_a_comment_hides_nothing(self) -> None:
        lines = [
            "a: {b: 'x # y', image: evil:1}",
            "a: {n: it's, b: ' # x', image: evil:1}",
            'a: {n: x"y, b: \'" # z\', image: evil:1}',
            "a: {n: v\u3000#2, image: evil:1}",
            "a: {b: 'foo",
            "  bar # baz', image: evil:1}",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo_and_add(root, {"compose.yaml": "\n".join(lines) + "\n"})
            proc = _run_check(root)
            found = [line.split(": ", 1)[0] for line in proc.stdout.splitlines()]
            self.assertEqual(found, [f"compose.yaml:{n}" for n in (1, 2, 3, 4, 6)], proc.stdout)

    def test_malformed_ref_is_rejected(self) -> None:
        ok = f"alpine@sha256:{SHA256_OK}"
        lines = [
            f'image: "{ok}',
            f"image: '{ok}''evil'",
            f'image: "{ok}"evil',
            f'image: "evil:1" "{ok}"',
            f'image: "{ok}\\"evil"',
            f"container: evil:1 {ok} # , image: evil:1",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_repo_and_add(root, {"compose.yaml": "\n".join(lines) + "\n"})
            proc = _run_check(root)
            found = [line.split(": ", 1)[0] for line in proc.stdout.splitlines()]
            self.assertEqual(found, [f"compose.yaml:{n}" for n in range(1, len(lines) + 1)], proc.stdout)

    def test_chinese_and_space_filenames(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rel_df = "部署 設定/測試 Dockerfile"
            rel_yaml = "設定 目錄/服務 設定.yaml"
            # 測試檔名含中文與空格，確認 git ls-files -z 正確解碼與輸出路徑。
            _init_repo_and_add(
                root,
                {
                    rel_df: f"FROM alpine@sha256:{SHA256_OK}\n",
                    "部署 設定/範例.Dockerfile": "FROM nginx:latest\n",
                    rel_yaml: "image: python:3.12\n",
                },
            )
            proc = _run_check(root)
            self.assertEqual(proc.returncode, 1)
            lines = proc.stdout.strip().splitlines()
            self.assertEqual(len(lines), 2, proc.stdout)
            self.assertTrue(any(line.startswith("部署 設定/範例.Dockerfile:1: ") for line in lines))
            self.assertTrue(any(line.startswith("設定 目錄/服務 設定.yaml:1: ") for line in lines))


if __name__ == "__main__":
    unittest.main()
