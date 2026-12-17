#!/usr/bin/env python3
"""把 OpenMV IDE 的“自动更新检查 / 下载按钮”链接改到本仓库。

上游 `qt-creator/src/plugins/openmv/openmvplugin.cpp` 在 IDE 启动时会请求：

    https://raw.githubusercontent.com/openmv/openmv-ide-version/main/openmv-ide-version.txt

如果返回的版本号大于当前 IDE 版本，就弹出 "Update Available" 提示框；用户点击
"Download" 按钮后打开：

    https://openmv.io/pages/download

本脚本把这两个地址替换为：

    检查：https://raw.githubusercontent.com/<repo>/<branch>/version.txt
    下载：https://github.com/<repo>/releases/latest

`version.txt` 由本仓库 workflow 在发布 master 构建后自动写成当前 IDE 版本号，
所以装着旧版本的用户会被提示升级，并跳转到本仓库 Releases 的最新（非预发布）构建。

脚本可重复执行（幂等）：
- 已是本仓库地址：跳过；
- 找不到上游地址（上游重构了更新检查）：默认报错退出；加 `--optional` 时只警告不报错
  （用于重建老 tag 时容错）。

用法：
    python patch_update_url.py <openmv 插件源码目录> \
        [--repo daitcl/openmv-ide] [--branch main] [--optional]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

UPSTREAM_CHECK_URL = "https://raw.githubusercontent.com/openmv/openmv-ide-version/main/openmv-ide-version.txt"
UPSTREAM_DOWNLOAD_URL = "https://openmv.io/pages/download"


def ensure_utf8_stdio() -> None:
    """Windows CI 下标准输出默认可能是 cp1252，改为 UTF-8 避免中文报错。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Redirect OpenMV IDE auto-update check to this repository")
    parser.add_argument("plugin_dir", nargs="?", default="qt-creator/src/plugins/openmv",
                        help="openmv 插件源码目录（包含 openmvplugin.cpp）")
    parser.add_argument("--repo", default="daitcl/openmv-ide", help="本仓库 owner/name")
    parser.add_argument("--branch", default="main", help="存放 version.txt 的分支")
    parser.add_argument("--optional", action="store_true",
                        help="找不到上游地址时只警告、不视为失败（用于重建历史 tag）")
    args = parser.parse_args()

    plugin_file = Path(args.plugin_dir) / "openmvplugin.cpp"
    if not plugin_file.is_file():
        print(f"[error] 找不到文件: {plugin_file}", file=sys.stderr)
        return 1

    new_check_url = f"https://raw.githubusercontent.com/{args.repo}/{args.branch}/version.txt"
    new_download_url = f"https://github.com/{args.repo}/releases/latest"

    text = plugin_file.read_text(encoding="utf-8")
    original = text
    missing: list[str] = []

    replacements = (
        ("更新检查地址", UPSTREAM_CHECK_URL, new_check_url),
        ("下载按钮地址", UPSTREAM_DOWNLOAD_URL, new_download_url),
    )
    for label, old, new in replacements:
        if new in text:
            print(f"[skip] {plugin_file.name}: {label} 已指向本仓库（{new}）")
        elif old in text:
            count = text.count(old)
            text = text.replace(old, new)
            print(f"[ok] {plugin_file.name}: {label} x{count} -> {new}")
        else:
            missing.append(label)

    if missing:
        msg = (
            f"[warn] {plugin_file.name} 中未找到上游{'/'.join(missing)}，"
            "上游更新检查代码可能已改动。"
        )
        if not args.optional:
            print(msg + "请检查 scripts/patch_update_url.py 并更新匹配规则。", file=sys.stderr)
            return 1
        print(msg + "（--optional，跳过该项继续构建）")
        expected = [new for label, old, new in replacements if label not in missing]
    else:
        expected = [new for _, _, new in replacements]

    if text != original:
        plugin_file.write_text(text, encoding="utf-8", newline="")

    # 校验：目标地址必须都在，成功替换的旧地址不应再残留
    patched = plugin_file.read_text(encoding="utf-8")
    for new in expected:
        if new not in patched:
            print(f"[error] {plugin_file.name}: 补丁后仍未包含新地址: {new}", file=sys.stderr)
            return 1
    for label, old, new in replacements:
        if label not in missing and old in patched:
            print(f"[error] {plugin_file.name}: 仍残留官方地址: {old}", file=sys.stderr)
            return 1

    print("[done] 自动更新检查 / 下载地址补丁已处理并校验通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())