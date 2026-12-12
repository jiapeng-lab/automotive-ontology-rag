#!/usr/bin/env python3
"""
提交前防密钥泄漏检查脚本（可单独运行，也可挂入 .git/hooks/pre-commit）。
扫描暂存区（或全部跟踪文件）是否包含疑似 API Key、Token 或敏感文件。
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

SECRET_PATTERNS = [
    ("OpenAI/DeepSeek API Key", re.compile(r"sk-[A-Za-z0-9]{16,}")),
    ("GitHub Token", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ("AWS Access Key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("Bearer Real Token", re.compile(r"Bearer\s+[A-Za-z0-9_\-\.]{20,}")),
    ("Private Key Header", re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]

FORBIDDEN_NAMES = {".env", ".env.local", ".env.prod", ".env.production"}


def get_files_to_check() -> list[str]:
    mode = "--staged" if "--staged" in sys.argv else "--all"
    cmd = ["git", "diff", "--cached", "--name-only"] if mode == "--staged" else ["git", "ls-files"]
    out = subprocess.check_output(cmd, text=True).strip()
    return [line for line in out.splitlines() if line]


def main() -> int:
    files = get_files_to_check()
    issues: list[str] = []

    for f in files:
        p = Path(f)
        if p.name in FORBIDDEN_NAMES or (p.name.startswith(".env.") and p.name != ".env.example"):
            issues.append(f"[禁止提交敏感文件] {f}")
            continue
        if not p.exists() or p.is_dir() or p.suffix.lower() in {".pdf", ".png", ".jpg", ".xlsx", ".zip"}:
            continue
        try:
            content = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for lineno, line in enumerate(content.splitlines(), 1):
            for label, pat in SECRET_PATTERNS:
                if pat.search(line):
                    issues.append(f"[{label}] {f}:{lineno}")

    if issues:
        print("❌ 密钥安全检查未通过，已拦截提交：")
        for item in issues:
            print("  -", item)
        return 1

    print(f"✅ 密钥安全检查通过（已扫描 {len(files)} 个文件，未发现 API Key 或敏感凭证）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
