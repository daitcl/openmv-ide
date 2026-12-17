#!/usr/bin/env python3
"""从上游 openmv-ide 的 CI 配置里解析 Windows 版 Qt 构建参数。

上游 `.github/workflows/main.yml` 的 "Install Qt on Windows" 步骤里写明了编译
所需的 Qt 版本、架构、模块与工具。上游升级 Qt 时，只要把这里的值同步过去，
本仓库的 workflow 就能继续编译。

解析失败时回退到内置默认值（与 2026-12 上游配置一致），并把结果以
`key=value` 形式打印到标准输出，可直接重定向到 GitHub Actions 的
$GITHUB_OUTPUT。提示信息一律输出到标准错误。

用法：
    python resolve_qt_config.py <上游 main.yml 路径>
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# 与当前上游 CI 保持一致的兜底默认值
DEFAULTS = {
    "aqtsource": "git+https://github.com/miurahr/aqtinstall.git@076e1659807d0b362a3ed684d54c2e9c775eb9c7",
    "version": "6.12.0",
    "arch": "win64_mingw",
    "modules": "qtimageformats qtserialport qt5compat qthttpserver",
    "tools": "tools_cmake tools_ifw tools_ninja tools_mingw1310",
}
KEYS = ("aqtsource", "version", "arch", "modules", "tools")


def ensure_utf8_stdio() -> None:
    """Windows CI 下标准输出默认可能是 cp1252，改为 UTF-8 避免中文报错。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def parse_upstream_workflow(path: Path) -> dict[str, str]:
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()

    start = None
    for i, line in enumerate(lines):
        if "Install Qt on Windows" in line:
            start = i
            break
    if start is None:
        return {}

    base_indent = len(lines[start]) - len(lines[start].lstrip())
    out: dict[str, str] = {}
    in_with = False

    for raw in lines[start + 1:]:
        stripped = raw.strip()
        indent = len(raw) - len(raw.lstrip())
        # 遇到同级的下一个步骤（"- name: ..."）就结束
        if stripped.startswith("- ") and indent <= base_indent:
            break
        if not stripped or stripped.startswith("#"):
            continue
        if not in_with:
            if stripped == "with:" or stripped.startswith("with:"):
                in_with = True
            continue
        m = re.match(r"([A-Za-z_][\w-]*)\s*:\s*(.+?)\s*$", stripped)
        if not m:
            continue
        key, val = m.group(1), _unquote(m.group(2))
        if key in KEYS and val:
            out[key] = val

    return out


def main() -> int:
    ensure_utf8_stdio()
    cfg = dict(DEFAULTS)

    if len(sys.argv) < 2:
        print("warn: 未提供上游 workflow 路径，使用内置默认值", file=sys.stderr)
    else:
        src = Path(sys.argv[1])
        if not src.is_file():
            print(f"warn: 找不到 {src}，使用内置默认值", file=sys.stderr)
        else:
            try:
                parsed = parse_upstream_workflow(src)
            except Exception as exc:  # noqa: BLE001
                print(f"warn: 解析 {src} 失败（{exc}），使用内置默认值", file=sys.stderr)
                parsed = {}
            if parsed:
                for k in KEYS:
                    if parsed.get(k):
                        cfg[k] = parsed[k]
                print(f"info: 已从上游 workflow 读取 Qt 配置: {parsed}", file=sys.stderr)
            else:
                print("warn: 未在上游 workflow 中找到 Qt 配置，使用内置默认值", file=sys.stderr)

    # 基本校验：万一上游格式异常，避免把坏值传给 install-qt-action
    if not re.fullmatch(r"\d+\.\d+(\.\d+)?", cfg["version"]):
        print(f"warn: version 值异常（{cfg['version']!r}），回退默认值", file=sys.stderr)
        cfg["version"] = DEFAULTS["version"]
    if not cfg["arch"]:
        cfg["arch"] = DEFAULTS["arch"]
    if not cfg["modules"]:
        cfg["modules"] = DEFAULTS["modules"]
    if not cfg["tools"]:
        cfg["tools"] = DEFAULTS["tools"]
    if not cfg["aqtsource"].startswith(("git+", "http", "aqtinstall")):
        cfg["aqtsource"] = DEFAULTS["aqtsource"]

    for k in KEYS:
        print(f"{k}={cfg[k]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())