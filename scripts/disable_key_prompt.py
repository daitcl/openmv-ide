#!/usr/bin/env python3
"""禁用 OpenMV IDE 连接未注册设备时自动弹出的 Key 注册提示。

上游 openmv-ide 在 `qt-creator/src/plugins/openmv/openmvpluginconnect.cpp` 的连接
流程中，收到服务器返回的 `<p>No</p>`（设备未注册）后会执行：

    QTimer::singleShot(0, this, [this, board, id, vendor] { registerOpenMVCam(board, id, vendor); });

随后 `registerOpenMVCam()`（openmvplugin.cpp）会连续弹出三个
"Unregistered OpenMV Cam Detected" 提示框。

本脚本只把这一行自动调用注释掉；状态栏的 Unregistered 标记、手动注册按钮和注册
对话框都保持不变。脚本可重复执行（幂等）；若上游代码重构导致匹配失败，会以非零
退出码报错，避免 CI 悄悄产出未打补丁的安装包。

用法：
    python disable_key_prompt.py <openmv 插件源码目录>
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

MARKER = "[nokey-patch]"

# 自动弹出 Key 提示的调用，允许跨行、任意缩进和捕获列表变化
AUTO_PROMPT_RE = re.compile(
    r"(?P<indent>^[ \t]*)"
    r"QTimer::singleShot\s*\(\s*0\s*,\s*this\s*,\s*\[[^\]]*\]\s*\{\s*"
    r"registerOpenMVCam\s*\([^;{}]*\)\s*;\s*\}\s*\)\s*;",
    re.MULTILINE,
)


def ensure_utf8_stdio() -> None:
    """Windows CI（PowerShell 管道）下标准输出默认可能是 cp1252，改为 UTF-8 避免中文报错。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass


def strip_cpp_comments(src: str) -> str:
    """粗粒度去掉 C/C++ 注释，仅用于检查是否还有生效的调用。"""
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    src = re.sub(r"//[^\n]*", "", src)
    return src


def verify(path: Path) -> None:
    code = strip_cpp_comments(path.read_text(encoding="utf-8"))
    if re.search(r"registerOpenMVCam\s*\(", code):
        raise SystemExit(
            f"[error] {path.name} 中仍然存在生效的 registerOpenMVCam(...) 调用，补丁未生效。"
        )


def patch_connect_file(path: Path) -> None:
    text = path.read_text(encoding="utf-8")

    if MARKER in text:
        print(f"[skip] {path.name} 已包含 {MARKER} 标记，跳过")
        return

    match = AUTO_PROMPT_RE.search(text)
    if match:
        stmt = match.group(0).strip()
        replacement = f"{match.group('indent')}/* {MARKER} 已禁用自动弹出 Key 注册提示: {stmt} */"
        new_text = text[: match.start()] + replacement + text[match.end():]
        path.write_text(new_text, encoding="utf-8", newline="")
        print(f"[ok] {path.name}: 已注释自动弹出提示的调用")
        return

    # 兜底：按行查找同时包含 singleShot 与 registerOpenMVCam( 的未注释行
    lines = text.splitlines(keepends=True)
    hit = False
    for i, line in enumerate(lines):
        before_call = line.split("registerOpenMVCam(")[0]
        if "singleShot" in line and "registerOpenMVCam(" in line and "//" not in before_call and "/*" not in before_call:
            indent = line[: len(line) - len(line.lstrip())]
            newline = "\n" if line.endswith("\n") else ""
            lines[i] = f"{indent}// {MARKER} 已禁用自动弹出 Key 注册提示: {line.strip()}{newline}"
            hit = True
            print(f"[ok] {path.name}:{i + 1}: 已注释自动弹出提示的调用（逐行兜底）")
    if hit:
        path.write_text("".join(lines), encoding="utf-8", newline="")
        return

    raise SystemExit(
        f"[error] 未在 {path} 中找到自动弹出 Key 提示的 "
        "QTimer::singleShot(... registerOpenMVCam ...) 调用。\n"
        "上游代码可能已重构，请检查该文件并更新 scripts/disable_key_prompt.py 中的匹配规则。"
    )


def main() -> int:
    ensure_utf8_stdio()
    if len(sys.argv) > 2:
        print(__doc__)
        return 2

    plugin_dir = Path(sys.argv[1]) if len(sys.argv) == 2 else Path("qt-creator/src/plugins/openmv")
    connect_file = plugin_dir / "openmvpluginconnect.cpp"
    plugin_file = plugin_dir / "openmvplugin.cpp"

    for f in (connect_file, plugin_file):
        if not f.is_file():
            print(f"[error] 找不到文件: {f}", file=sys.stderr)
            return 1

    # 确认 registerOpenMVCam 仍然定义在 openmvplugin.cpp，说明文件布局未被上游改动
    if "OpenMVPlugin::registerOpenMVCam(" not in plugin_file.read_text(encoding="utf-8"):
        print(
            f"[error] {plugin_file} 中未找到 OpenMVPlugin::registerOpenMVCam 定义，上游代码可能已重构。",
            file=sys.stderr,
        )
        return 1

    patch_connect_file(connect_file)
    verify(connect_file)
    print("[done] 免 Key 提示补丁已应用并校验通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())