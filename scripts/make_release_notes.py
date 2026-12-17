#!/usr/bin/env python3
"""生成 OpenMV IDE 免 Key 提示版的 GitHub Release 说明。

将 Release 说明写入 --out 指定的文件，并把 Release 标题打印到标准输出。

用法：
    python make_release_notes.py --version 4.2.0 --sha <full-upstream-sha> \
        --workflow-url <run-url> --sums dist/SHA256SUMS.txt --out release-notes.md \
        [--upstream-tag v5.1.1]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def ensure_utf8_stdio() -> None:
    """Windows 下标准输出默认可能是 cp1252，改为 UTF-8 避免中文报错。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass


TEMPLATE = """## OpenMV IDE {version}（免 Key 注册提示版）

- 上游源码：openmv/openmv-ide@[`{sha}`](https://github.com/openmv/openmv-ide/commit/{sha}){tag_line}
- 构建记录：{url}
- 修改内容：
  1. 注释掉 `openmvpluginconnect.cpp` 中“设备未注册时自动弹出 Key 提示框”的 `QTimer::singleShot(... registerOpenMVCam ...)` 调用；
  2. 自动更新检查指向本仓库：启动时读取 `https://raw.githubusercontent.com/daitcl/openmv-ide/main/version.txt`，若本仓库发布了更新的版本则提示升级，点击 **Download** 打开 `https://github.com/daitcl/openmv-ide/releases/latest`。
  其余功能与官方一致。
- 构建类型：Release，**未签名**（Windows SmartScreen 可能提示，选择“更多信息 → 仍要运行”；Smart App Control 开启时可能拦截未签名程序）。

### 文件说明

| 文件 | 说明 |
| --- | --- |
{files_table}

### SHA-256

```text
{sums}
```

> 非官方构建，基于 openmv-ide 开源代码（GPLv3），仅供学习与个人使用。Key 用于支持 OpenMV 开源生态，如有能力请支持正版。
"""


def describe_file(name: str, version: str) -> str:
    if name.endswith(".exe"):
        return "Windows 安装包（Qt Installer Framework）"
    if name.endswith(".zip"):
        return "免安装压缩包：解压后以管理员身份运行 `setup.cmd` 安装驱动，再运行 `bin\\openmvide.exe`"
    if name == "SHA256SUMS.txt":
        return "SHA-256 校验值"
    return f"`{name}`"


def build_files_table(sums: str, version: str) -> str:
    rows = []
    for line in sums.splitlines():
        parts = line.strip().split()
        if len(parts) < 2:
            continue
        name = parts[-1].lstrip("*")
        if name.startswith("./"):
            name = name[2:]
        rows.append(f"| `{name}` | {describe_file(name, version)} |")
    return "\n".join(rows)


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Generate release notes for the OpenMV IDE no-key-prompt build")
    parser.add_argument("--version", required=True, help="OpenMV IDE version, e.g. 4.2.0")
    parser.add_argument("--sha", required=True, help="Full upstream openmv-ide commit SHA")
    parser.add_argument("--workflow-url", default="", help="URL of the GitHub Actions run")
    parser.add_argument("--sums", required=True, help="Path to SHA256SUMS.txt")
    parser.add_argument("--out", required=True, help="Output markdown path")
    parser.add_argument("--upstream-tag", default="",
                        help="上游 tag（重建历史版本时填写，例如 v5.1.1）")
    args = parser.parse_args()

    sums = Path(args.sums).read_text(encoding="utf-8").strip()
    upstream_tag = args.upstream_tag.strip()
    tag_line = ""
    if upstream_tag:
        tag_line = (
            f"\n- 上游版本：tag [`{upstream_tag}`](https://github.com/openmv/openmv-ide/releases/tag/{upstream_tag})"
            "（历史版本回填构建，Release 标记为 pre-release，不会占用 `releases/latest`）"
        )
    notes = TEMPLATE.format(
        version=args.version,
        sha=args.sha,
        tag_line=tag_line,
        url=args.workflow_url or "-",
        files_table=build_files_table(sums, args.version),
        sums=sums,
    )
    Path(args.out).write_text(notes, encoding="utf-8")
    if upstream_tag:
        print(f"OpenMV IDE {args.version} 免 Key 提示版 ({upstream_tag})")
    else:
        print(f"OpenMV IDE {args.version} 免 Key 提示版 ({args.sha[:7]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())