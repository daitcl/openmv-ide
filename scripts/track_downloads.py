#!/usr/bin/env python3
"""统计 GitHub Releases 累计下载量，并生成 README 用的趋势 SVG。

每次运行抓取仓库所有 Release 附件的 download_count 总和，按北京时间记录一条
每日快照到 stats/downloads.json，然后用纯标准库重绘 stats/downloads.svg。
GitHub API 不提供历史下载曲线，所以曲线从本脚本首次运行开始按天累积。
"""

from __future__ import annotations

import json
import math
import os
import sys
import tempfile
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = REPO_ROOT / "stats" / "downloads.json"
SVG_FILE = REPO_ROOT / "stats" / "downloads.svg"
DEFAULT_REPO = "daitcl/openmv-ide"
CST = timezone(timedelta(hours=8))


def log(msg: str) -> None:
    print(f"[downloads] {msg}")


def fetch_releases(repo: str, token: str | None) -> list[dict]:
    releases: list[dict] = []
    page = 1
    while True:
        url = (
            f"https://api.github.com/repos/{repo}/releases"
            f"?per_page=100&page={page}"
        )
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "openmv-ide-downloads-tracker",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=60) as resp:
            batch = json.load(resp)
        if not isinstance(batch, list):
            raise RuntimeError(f"GitHub API 返回格式异常: {type(batch).__name__}")
        releases.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return releases


def count_downloads(releases: list[dict]) -> int:
    total = 0
    for rel in releases:
        for asset in rel.get("assets") or []:
            total += int(asset.get("download_count") or 0)
    return total


def load_history() -> list[dict]:
    if not DATA_FILE.exists():
        return []
    try:
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"无法解析 {DATA_FILE}: {exc}")
    history = data.get("history") if isinstance(data, dict) else None
    if not isinstance(history, list):
        return []
    cleaned: list[dict] = []
    for point in history:
        try:
            d = str(point["date"])
            date.fromisoformat(d)
            cleaned.append({"date": d, "total": int(point["total"])})
        except (KeyError, TypeError, ValueError):
            continue
    cleaned.sort(key=lambda p: p["date"])
    return cleaned


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def nice_step(raw: float) -> float:
    """把刻度间隔取整到 1/2/2.5/5 × 10^n，且至少为 1。"""
    if raw <= 1:
        return 1
    exp = math.floor(math.log10(raw))
    base = 10**exp
    frac = raw / base
    for candidate in (1, 2, 2.5, 5, 10):
        if frac <= candidate:
            return candidate * base
    return 10 * base


def fmt_int(value: float) -> str:
    return f"{int(round(value)):,}"


def esc(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def render_svg(history: list[dict], repo: str) -> str:
    width, height = 760, 300
    left, right, top, bottom = 68, 724, 68, 248
    plot_w = right - left
    plot_h = bottom - top

    totals = [max(0, int(p["total"])) for p in history]
    current = totals[-1] if totals else 0
    latest_date = history[-1]["date"] if history else date.today().isoformat()

    raw_max = max(max(totals, default=0), 4)
    step = nice_step(raw_max / 4)
    y_max = math.ceil(raw_max / step) * step
    if y_max <= 0:
        y_max = 4.0
    tick_count = int(round(y_max / step))
    # 刻度过多时改用 5 等分，保持图面干净
    if tick_count > 6:
        step = y_max / 5
        tick_count = 5

    # 横坐标：按真实日期等比例映射（同一天只有一条快照）
    dates = [date.fromisoformat(p["date"]) for p in history]
    if dates:
        d0, d1 = dates[0], dates[-1]
        span = max((d1 - d0).days, 1)
    else:
        d0 = d1 = date.fromisoformat(latest_date)
        span = 1

    def x_of(d: date) -> float:
        if len(history) <= 1:
            return left + plot_w / 2
        return left + plot_w * ((d - d0).days / span)

    def y_of(v: float) -> float:
        return bottom - plot_h * (v / y_max)

    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="OpenMV IDE 免 Key 构建累计下载量趋势">'
    )
    parts.append(
        "  <defs>\n"
        '    <linearGradient id="dlArea" x1="0" y1="0" x2="0" y2="1">\n'
        '      <stop offset="0%" stop-color="#0969da" stop-opacity="0.30"/>\n'
        '      <stop offset="100%" stop-color="#0969da" stop-opacity="0.02"/>\n'
        "    </linearGradient>\n"
        "  </defs>\n"
        f'  <rect width="{width}" height="{height}" rx="12" fill="#f6f8fa"/>'
    )
    font = (
        "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans SC', "
        "'Microsoft YaHei', sans-serif"
    )
    parts.append(
        f'  <g font-family="{esc(font)}" fill="#24292f">\n'
        f'    <text x="32" y="36" font-size="16" font-weight="600">累计下载量趋势</text>\n'
        f'    <text x="{right}" y="36" text-anchor="end" font-size="13" fill="#57606a">'
        f'总计 <tspan font-size="15" font-weight="700" fill="#0969da">{fmt_int(current)}</tspan> 次'
        f"</text>\n"
        f'    <text x="32" y="54" font-size="11" fill="#8c959f">{esc(repo)} · 每日自动统计（GitHub Releases 全部附件）</text>\n'
        "  </g>"
    )

    # 网格与 Y 轴刻度
    grid: list[str] = []
    for i in range(tick_count + 1):
        value = step * i
        y = y_of(value)
        dash = "" if i == 0 else ' stroke-dasharray="4 4"'
        grid.append(
            f'    <line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" '
            f'stroke="#d0d7de" stroke-width="1"{dash}/>'
        )
        label = fmt_int(value) if step >= 1 else f"{value:g}"
        grid.append(
            f'    <text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" '
            f'font-size="11" fill="#57606a">{esc(label)}</text>'
        )
    parts.append(f'  <g font-family="{esc(font)}">\n' + "\n".join(grid) + "\n  </g>")

    if history:
        points = [(x_of(d), y_of(t)) for d, t in zip(dates, totals)]
        if len(points) >= 2:
            poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
            area = (
                f"{points[0][0]:.1f},{bottom:.1f} "
                + poly
                + f" {points[-1][0]:.1f},{bottom:.1f}"
            )
            parts.append(f'  <polygon points="{area}" fill="url(#dlArea)"/>')
            parts.append(
                f'  <polyline points="{poly}" fill="none" stroke="#0969da" '
                f'stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>'
            )
        # 最后一个数据点高亮
        lx, ly = points[-1]
        parts.append(
            f'  <circle cx="{lx:.1f}" cy="{ly:.1f}" r="5" fill="#0969da" '
            f'stroke="#f6f8fa" stroke-width="2"/>'
        )
        # 单点时在点旁边显示说明（靠近顶部时放到点下方）
        if len(points) == 1:
            label_y = ly - 14 if ly - 14 >= top + 4 else ly + 22
            parts.append(
                f'  <text x="{lx:.1f}" y="{label_y:.1f}" text-anchor="middle" '
                f'font-family="{esc(font)}" font-size="11" fill="#57606a">'
                f"已记录 {esc(latest_date)} 快照，后续每天更新</text>"
            )

        # X 轴日期标签（最多 5 个）
        n = len(dates)
        if n == 1:
            idxs = [0]
        else:
            max_labels = min(5, n)
            idxs = sorted({round(i * (n - 1) / (max_labels - 1)) for i in range(max_labels)})
        xlabels = []
        for idx in idxs:
            d = dates[idx]
            label = d.strftime("%m-%d")
            x = x_of(d)
            anchor = "middle"
            if x < left + 25:
                anchor = "start"
            elif x > right - 25:
                anchor = "end"
            xlabels.append(
                f'    <text x="{x:.1f}" y="{bottom + 20}" text-anchor="{anchor}" '
                f'font-size="11" fill="#57606a">{esc(label)}</text>'
            )
        parts.append(f'  <g font-family="{esc(font)}">\n' + "\n".join(xlabels) + "\n  </g>")

    parts.append("</svg>\n")
    return "\n".join(parts)


def main() -> int:
    repo = (
        os.environ.get("GITHUB_REPOSITORY")
        or os.environ.get("DOWNLOAD_REPO")
        or DEFAULT_REPO
    )
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""

    log(f"拉取 {repo} 的 Releases...")
    releases = fetch_releases(repo, token or None)
    total = count_downloads(releases)
    log(f"共 {len(releases)} 个 Release，当前累计下载 {total} 次")

    today = datetime.now(CST).date().isoformat()
    history = load_history()
    existing = next((p for p in history if p["date"] == today), None)
    if existing:
        if existing["total"] != total:
            log(f"更新今日快照：{existing['total']} -> {total}")
        existing["total"] = total
    else:
        history.append({"date": today, "total": total})
        log(f"新增今日快照：{today} = {total}")
    history.sort(key=lambda p: p["date"])

    data = {
        "repo": repo,
        "updated_at": datetime.now(CST).isoformat(timespec="seconds"),
        "history": history,
    }
    atomic_write(
        DATA_FILE,
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
    )
    atomic_write(SVG_FILE, render_svg(history, repo))
    log(f"已写入 {DATA_FILE.relative_to(REPO_ROOT)} 与 {SVG_FILE.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())