#!/usr/bin/env python3
"""生成 OpenMV IDE 免 Key 提示版的中英双语 GitHub Release 说明。

将 Release 说明写入 --out 指定的文件，并把 Release 标题打印到标准输出。
可以通过 --official-notes-file 传入上游官方 Release 说明（英文原文），脚本会
自动匹配内置的中文翻译并一起展示。翻译映射按英文原文的 SHA-256 匹配，避免
上游 release body 更新后误用旧翻译。

用法：
    python make_release_notes.py --version 4.2.0 --sha <full-upstream-sha> \
        --workflow-url <run-url> --sums dist/SHA256SUMS.txt \
        --official-notes-file upstream-notes.md --out release-notes.md
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ZH_NOTES_FILE = Path(__file__).with_name("official_notes_zh.json")
VERSION_URL = "https://raw.githubusercontent.com/daitcl/openmv-ide/main/version.txt"
LATEST_URL = "https://github.com/daitcl/openmv-ide/releases/latest"


def ensure_utf8_stdio() -> None:
    """Windows 下标准输出默认可能是 cp1252，改为 UTF-8 避免中文报错。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass


TEMPLATE = """## OpenMV IDE {version}（免 Key 注册提示版） / No-Key-Prompt Build

### 构建信息 / Build Info

- 上游源码 / Upstream source：openmv/openmv-ide@[`{sha}`](https://github.com/openmv/openmv-ide/commit/{sha})
{upstream_tag_line}- 构建记录 / Build run：{url}
- 修改内容 / Changes：
  1. 注释掉 `openmvpluginconnect.cpp` 中“设备未注册时自动弹出 Key 提示框”的 `QTimer::singleShot(... registerOpenMVCam ...)` 调用。  
     Comment out the `QTimer::singleShot(... registerOpenMVCam ...)` call in `openmvpluginconnect.cpp` that automatically shows the Key registration prompt when an unregistered device is connected.
  2. 自动更新检查指向本仓库：启动时读取 `{version_url}`，若本仓库发布了更新的版本则提示升级，点击 **Download** 打开 `{latest_url}`。  
     Redirect the auto-update check to this repository: read `{version_url}` on startup and, if a newer build is available here, offer an update whose **Download** button opens `{latest_url}`.
  3. 其余功能与官方一致 / All other functionality is identical to the official build.
- 构建类型 / Build type：Release，**未签名 / unsigned**（Windows SmartScreen 可能提示，选择“更多信息 → 仍要运行”；Smart App Control 开启时可能拦截未签名程序。 / Windows SmartScreen may warn — choose "More info" → "Run anyway"; Smart App Control may block unsigned binaries.）

### 官方更新说明 / Official Release Notes

#### 中文

{official_zh}

#### English

{official_en}

### 文件说明 / Files

| 文件 / File | 说明 / Description |
| --- | --- |
{files_table}

### SHA-256

```text
{sums}
```

> 非官方构建，基于 openmv-ide 开源代码（GPLv3），仅供学习与个人使用。Key 用于支持 OpenMV 开源生态，如有能力请支持正版。  
> Unofficial build based on the open-source openmv-ide project (GPLv3), for learning and personal use only. If you can, please support the official OpenMV ecosystem.
"""


def normalize_notes(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


def text_sha256(text: str) -> str:
    return hashlib.sha256(normalize_notes(text).encode("utf-8")).hexdigest()


def load_zh_translations() -> dict[str, str]:
    if not ZH_NOTES_FILE.exists():
        return {}
    try:
        data = json.loads(ZH_NOTES_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[warn] 无法读取 {ZH_NOTES_FILE.name}: {exc}", file=sys.stderr)
        return {}
    entries = data.get("entries", []) if isinstance(data, dict) else []
    result: dict[str, str] = {}
    for item in entries:
        if isinstance(item, dict) and item.get("sha256") and item.get("zh"):
            result[str(item["sha256"])] = str(item["zh"])
    return result


def demote_headings(text: str, extra: int = 3) -> str:
    """把上游 Markdown 标题降级，避免破坏本说明的标题层级。"""
    lines: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        if not in_fence:
            match = re.match(r"^(#{1,6})(\s+.*)$", line)
            if match:
                level = min(len(match.group(1)) + extra, 6)
                line = "#" * level + match.group(2)
        lines.append(line)
    return "\n".join(lines)


def describe_file(name: str, version: str) -> str:
    if name.endswith(".exe"):
        return "Windows 安装包（Qt Installer Framework） / Windows installer (Qt Installer Framework)"
    if name.endswith(".zip"):
        return (
            "免安装压缩包：解压后以管理员身份运行 `setup.cmd` 安装驱动，再运行 `bin\\openmvide.exe` / "
            "Portable archive: extract, run `setup.cmd` as administrator to install drivers, then run `bin\\openmvide.exe`"
        )
    if name == "SHA256SUMS.txt":
        return "SHA-256 校验值 / SHA-256 checksums"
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


def render_notes(
    *,
    version: str,
    sha: str,
    workflow_url: str,
    sums: str,
    official_notes: str = "",
    upstream_tag: str = "",
) -> str:
    official_notes = normalize_notes(official_notes)
    if official_notes:
        zh = load_zh_translations().get(text_sha256(official_notes))
        if zh:
            official_zh = demote_headings(normalize_notes(zh))
        else:
            official_zh = "_该版本的官方更新说明暂无中文翻译，请参考下方英文原文。 / Chinese translation unavailable; see the English original below._"
        official_en = demote_headings(official_notes)
    else:
        official_zh = "_未获取到官方更新说明。 / Official release notes unavailable._"
        official_en = official_zh

    upstream_tag_line = ""
    if upstream_tag:
        upstream_tag_line = (
            f"- 上游版本 / Upstream tag：[`{upstream_tag}`]"
            f"(https://github.com/openmv/openmv-ide/releases/tag/{upstream_tag})\n"
        )

    return TEMPLATE.format(
        version=version,
        sha=sha,
        url=workflow_url or "-",
        version_url=VERSION_URL,
        latest_url=LATEST_URL,
        upstream_tag_line=upstream_tag_line,
        official_zh=official_zh,
        official_en=official_en,
        files_table=build_files_table(sums, version),
        sums=sums,
    )


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Generate bilingual release notes for the OpenMV IDE no-key-prompt build")
    parser.add_argument("--version", required=True, help="OpenMV IDE version, e.g. 4.2.0")
    parser.add_argument("--sha", required=True, help="Full upstream openmv-ide commit SHA")
    parser.add_argument("--workflow-url", default="", help="URL of the GitHub Actions run")
    parser.add_argument("--sums", required=True, help="Path to SHA256SUMS.txt")
    parser.add_argument("--official-notes-file", default="", help="Path to upstream official release notes (English markdown)")
    parser.add_argument("--out", required=True, help="Output markdown path")
    args = parser.parse_args()

    sums = Path(args.sums).read_text(encoding="utf-8").strip()
    official_notes = ""
    if args.official_notes_file:
        official_notes = Path(args.official_notes_file).read_text(encoding="utf-8")

    notes = render_notes(
        version=args.version,
        sha=args.sha,
        workflow_url=args.workflow_url,
        sums=sums,
        official_notes=official_notes,
    )
    Path(args.out).write_text(notes, encoding="utf-8")
    print(f"OpenMV IDE {args.version} 免 Key 提示版 ({args.sha[:7]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())