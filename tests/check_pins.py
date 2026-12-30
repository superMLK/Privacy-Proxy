#!/usr/bin/env python3
"""檢查 Git 追蹤檔案中的容器映像與 CI action 是否都已鎖定雜湊。"""

from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys

_LOCAL_PREFIX = "privacy-proxy-local/"
# 整個字串都要檢查：只看結尾的話，"x@sha256:…（引號不成對）或 evil x@sha256:… 也會過關
_DIGEST_RE = re.compile(r"""^[^\s"'$]+@sha256:[0-9a-fA-F]{64}$""")
_ACTION_PIN_RE = re.compile(
    r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[^@\s/]+)*@[0-9a-fA-F]{40}$"
)

_SYNTAX_RE = re.compile(r"^#\s*syntax\s*=\s*(\S+)", re.IGNORECASE)
_FROM_RE = re.compile(r"^FROM\s+(.*)$", re.IGNORECASE)
_COPY_RE = re.compile(r"^COPY\s+(.*)$", re.IGNORECASE)
_COPY_FROM_RE = re.compile(r"(?:^|\s)--from=(\S+)", re.IGNORECASE)
_MOUNT_RE = re.compile(r"--mount=(\S+)", re.IGNORECASE)


# 鍵可能加引號或寫在單行對應 {image: x} 裡；清單符號只認行首、{ 與 , 之後，
# 以免把文字值裡的「- uses:」當成鍵
_YAML_KEY_RE = re.compile(
    r"""(?:^|[{,])\s*(?:(?:---|[-?:])\s+)*["']?(image|container|uses)["']?\s*:(?=\s|$)"""
)
# 引號值的結尾引號後面只能接分隔符號或註解
_YAML_QUOTED_RE = re.compile(
    r"""("[^"\\]*(?:\\.[^"\\]*)*"|'[^']*(?:''[^']*)*')(?=\s*(?:$|[,}\]])|\s+#)"""
)
_VAR_IMAGE_RE = re.compile(
    r"^(?:export\s+|-\s+)?([A-Za-z_][A-Za-z0-9_]*_IMAGE)\s*(?:[:?]?=(?!=)|:(?!:))\s*(.+)$"
)

_CONFIG_FILENAMES = {"Makefile", "GNUmakefile", "makefile", ".env"}
_CONFIG_SUFFIXES = {".yml", ".yaml", ".env", ".mk", ".sh", ".bash", ".zsh", ".conf", ".ini", ".txt"}


def _strip_inline_comment(text: str) -> str:
    """移除引號外的行尾 # 註解（僅在行首或空白後生效）。"""
    quote: str | None = None
    i = 0
    while i < len(text):
        ch = text[i]
        if quote == '"':
            if ch == "\\" and i + 1 < len(text):
                i += 2
                continue
            if ch == '"':
                quote = None
        elif quote == "'":
            if ch == "'":
                if i + 1 < len(text) and text[i + 1] == "'":
                    i += 2
                    continue
                quote = None
        else:
            if ch in ('"', "'"):
                quote = ch
            elif ch == "#" and (i == 0 or text[i - 1].isspace()):
                return text[:i].strip()
        i += 1
    return text.strip()


def _yaml_value(text: str) -> str:
    if text[:1] in ('"', "'"):
        # 寫法不完整時原樣交給檢查端擋下
        quoted = _YAML_QUOTED_RE.match(text)
        return quoted[1] if quoted else text.strip()
    return re.split(r"[,}]", _strip_inline_comment(text))[0].strip()


def _yaml_code(line: str) -> str:
    """去掉行尾註解；無法確定是註解時保留整行，寧可多比對。"""
    code = _strip_inline_comment(line)
    before, _, comment = line[len(code) :].partition("#")
    # YAML 只認空格或 Tab 後的 #（全形空格不算）；撇號會讓引號判斷錯位，
    # 而真正的鍵若在引號字串後面，被切掉的部分一定含有引號
    if not before.endswith((" ", "\t")) or '"' in comment or "'" in comment:
        return line
    return code


def _unquote(text: str) -> str:
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ('"', "'"):
        return text[1:-1].strip()
    return text


def _has_digest(ref: str) -> bool:
    return _DIGEST_RE.search(ref) is not None


def _is_local_image(ref: str) -> bool:
    return "$" not in ref and ref.startswith(_LOCAL_PREFIX)


def _is_dockerfile(path: Path) -> bool:
    name = path.name
    return name == "Dockerfile" or name.startswith("Dockerfile.") or name.endswith(".Dockerfile")


def _is_config_file(path: Path) -> bool:
    return (
        path.name in _CONFIG_FILENAMES
        or path.name.startswith(".env.")
        or path.suffix.lower() in _CONFIG_SUFFIXES
    )


def _check_dockerfile(rel_posix: str, lines: list[str]) -> tuple[list[str], int]:
    issues: list[str] = []
    refs = 0
    stages: set[str] = set()

    for line_no, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if not stripped:
            continue

        syntax_match = _SYNTAX_RE.match(stripped)
        if syntax_match:
            ref = _unquote(syntax_match.group(1))
            refs += 1
            if not _has_digest(ref):
                issues.append(f"{rel_posix}:{line_no}: # syntax= 映像必須鎖定 sha256 digest（{ref}）")
            continue

        if stripped.startswith("#"):
            continue

        from_match = _FROM_RE.match(stripped)
        if from_match:
            tokens = from_match.group(1).split()
            idx = 0
            while idx < len(tokens) and tokens[idx].startswith("--"):
                idx += 1
            if idx >= len(tokens):
                continue
            ref = _unquote(tokens[idx])
            new_stage: str | None = None
            if idx + 2 < len(tokens) and tokens[idx + 1].lower() == "as":
                new_stage = tokens[idx + 2].lower()

            refs += 1
            if "$" in ref:
                issues.append(f"{rel_posix}:{line_no}: FROM 映像不可使用變數（{ref}）")
            elif ref.lower() != "scratch" and ref.lower() not in stages and not _has_digest(ref):
                issues.append(f"{rel_posix}:{line_no}: FROM 映像必須鎖定 sha256 digest（{ref}）")

            # 檢查完再加入階段名稱，避免 FROM foo AS foo 把自己當作已定義階段。
            if new_stage is not None:
                stages.add(new_stage)
            continue

        copy_match = _COPY_RE.match(stripped)
        if copy_match:
            for m_from in _COPY_FROM_RE.finditer(copy_match.group(1)):
                ref = _unquote(m_from.group(1))
                refs += 1
                if "$" in ref:
                    issues.append(f"{rel_posix}:{line_no}: COPY --from 不可使用變數（{ref}）")
                elif not ref.isdigit() and ref.lower() not in stages and not _has_digest(ref):
                    issues.append(f"{rel_posix}:{line_no}: COPY --from 必須鎖定 sha256 digest（{ref}）")

        for m_mount in _MOUNT_RE.finditer(stripped):
            for part in m_mount.group(1).split(","):
                if part.lower().startswith("from="):
                    ref = _unquote(part.split("=", 1)[1])
                    refs += 1
                    if "$" in ref:
                        issues.append(f"{rel_posix}:{line_no}: RUN --mount from= 不可使用變數（{ref}）")
                    elif not ref.isdigit() and ref.lower() not in stages and not _has_digest(ref):
                        issues.append(
                            f"{rel_posix}:{line_no}: RUN --mount from= 必須鎖定 sha256 digest（{ref}）"
                        )

    return issues, refs


def _check_image_ref(rel_posix: str, line_no: int, label: str, val: str) -> str | None:
    if "$" in val:
        return f"{rel_posix}:{line_no}: {label} 不可使用變數（{val}）"
    if _is_local_image(val) or _has_digest(val):
        return None
    return f"{rel_posix}:{line_no}: {label} 必須鎖定 sha256 digest 或使用 {_LOCAL_PREFIX} 前綴（{val}）"


def _check_yaml(rel_posix: str, is_github: bool, lines: list[str]) -> tuple[list[str], int]:
    issues: list[str] = []
    refs = 0

    for line_no, line in enumerate(lines, start=1):
        # BOM 不算空白，要另外去掉，否則行首的鍵會漏掉
        stripped = line.lstrip().lstrip("\ufeff").lstrip()
        if not stripped or stripped.startswith("#"):
            continue

        code = _yaml_code(stripped)
        keys = list(_YAML_KEY_RE.finditer(code))
        # 每個值只取到下一個鍵為止，也避免鍵很多的長行讓時間以平方成長
        for match, following in zip(keys, keys[1:] + [None]):
            key = match[1]
            if key == "uses" and not is_github:
                continue
            end = following.start() if following else None
            raw_val = _yaml_value(code[match.end() : end].lstrip())
            if not raw_val:
                continue
            val = _unquote(raw_val)
            refs += 1
            if key != "uses":
                err = _check_image_ref(rel_posix, line_no, f"{key}:", val)
                if err:
                    issues.append(err)
            elif val.startswith("./"):
                continue
            elif val.startswith("docker://"):
                if not _has_digest(val):
                    issues.append(f"{rel_posix}:{line_no}: docker:// action 必須鎖定 sha256 digest（{val}）")
            elif not _ACTION_PIN_RE.match(val):
                issues.append(f"{rel_posix}:{line_no}: uses action 必須鎖定為 40 位十六進位 SHA（{val}）")

    return issues, refs


def _extract_var_image_value(path: Path, raw_val: str) -> str | None:
    """篩選出常數映像值；若為變數參照、函式呼叫或非字串常數則回傳 None。"""
    if not raw_val or raw_val == "\\":
        return None
    if len(raw_val) >= 2 and raw_val[0] == raw_val[-1] and raw_val[0] in ('"', "'"):
        val = raw_val[1:-1].strip()
        if not val or val.startswith("$"):
            return None
        return val
    if raw_val[0] in ("$", "(", "{", "["):
        return None
    if raw_val.lower() in ("none", "null", "true", "false", "~"):
        return None
    if any(ch.isspace() for ch in raw_val):
        return None
    if any(ch in raw_val for ch in ("(", ")", "{", "}", "[", "]", ",", ";", "=", '"', "'")):
        return None
    # 在程式碼檔中，不含 / : @ 的裸識別字多半是變數參照，而非映像名稱。
    if not _is_config_file(path) and not any(sep in raw_val for sep in ("/", ":", "@")):
        return None
    return raw_val


def _check_var_images(rel_posix: str, path: Path, lines: list[str]) -> tuple[list[str], int]:
    if path.suffix.lower() == ".md" or rel_posix == "tests/test_check_pins.py":
        return [], 0

    issues: list[str] = []
    refs = 0
    for line_no, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if not stripped or stripped.startswith("#"):
            continue
        match = _VAR_IMAGE_RE.match(stripped)
        if not match:
            continue
        raw_val = _strip_inline_comment(match.group(2))
        val = _extract_var_image_value(path, raw_val)
        if val is None:
            continue
        refs += 1
        err = _check_image_ref(rel_posix, line_no, match.group(1), val)
        if err:
            issues.append(err)
    return issues, refs


def check_repo(root: Path) -> tuple[list[str], int, int]:
    """掃描指定 Git 倉庫根目錄中所有追蹤檔案，回傳 (問題清單, 檔案數, 引用數)。"""
    proc = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"執行 git ls-files 失敗：{err}")

    issues: list[str] = []
    files_checked = 0
    refs_checked = 0

    entries = [e for e in proc.stdout.split(b"\x00") if e]
    for raw_rel in entries:
        rel_posix = raw_rel.decode("utf-8", errors="surrogateescape")
        rel_path = Path(rel_posix)
        full_path = root / rel_path
        if not full_path.is_file() or full_path.is_symlink():
            continue
        try:
            raw_bytes = full_path.read_bytes()
        except OSError:
            continue
        if b"\x00" in raw_bytes:
            continue

        lines = raw_bytes.decode("utf-8", errors="replace").splitlines()
        files_checked += 1

        if _is_dockerfile(rel_path):
            file_issues, file_refs = _check_dockerfile(rel_posix, lines)
            issues.extend(file_issues)
            refs_checked += file_refs

        if rel_path.suffix.lower() in (".yml", ".yaml"):
            is_github = bool(rel_path.parts) and rel_path.parts[0] == ".github"
            file_issues, file_refs = _check_yaml(rel_posix, is_github, lines)
            issues.extend(file_issues)
            refs_checked += file_refs

        file_issues, file_refs = _check_var_images(rel_posix, rel_path, lines)
        issues.extend(file_issues)
        refs_checked += file_refs

    return issues, files_checked, refs_checked


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) > 1:
        print("用法：python3 tests/check_pins.py [根目錄]", file=sys.stderr)
        return 2

    root = Path(args[0]).resolve() if args else Path(__file__).resolve().parent.parent
    try:
        issues, files_checked, refs_checked = check_repo(root)
    except RuntimeError as exc:
        print(f"錯誤：{exc}", file=sys.stderr)
        return 1

    if issues:
        for issue in issues:
            print(issue)
        return 1

    print(f"檢查完成：共檢查 {files_checked} 個檔案、{refs_checked} 個引用，無問題。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
