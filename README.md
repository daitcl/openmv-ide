<h3 align="center">OpenMV IDE 免 Key 提示自动构建</h3>

---

<div align="center">
  <img src="https://img.shields.io/github/last-commit/daitcl/openmv-ide" alt="最后提交">
  <img src="https://img.shields.io/github/actions/workflow/status/daitcl/openmv-ide/build.yml" alt="构建状态">
  <a href="https://github.com/daitcl/openmv-ide/releases">
    <img src="https://img.shields.io/github/v/release/daitcl/openmv-ide?label=release" alt="最新发布">
  </a>
  <a href="https://github.com/daitcl/openmv-ide/releases">
    <img src="https://img.shields.io/github/downloads/daitcl/openmv-ide/total" alt="下载量">
  </a>
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/License-GPLv3-blue?style=flat-square" alt="GPLv3许可证">
  </a>
</div>

自动跟踪官方 [openmv/openmv-ide](https://github.com/openmv/openmv-ide) 源码，打两个极小的补丁：

1. 去掉连接未注册设备时自动弹出的 Key 注册提示框；
2. 把自动更新检查 / 下载按钮指向本仓库（不再弹去 openmv.io 下载）。

然后用 GitHub Actions 编译 Windows 安装包，并自动发布到本仓库的 Releases。

> 📖 **手动下载源码、打补丁、编译与打包的完整教程**：<https://www.daitcc.top/posts/822fa52c/>

> ⚠️ **这是非官方构建，与 OpenMV 团队无关。**
>
> - **原版仓库**：[openmv/openmv-ide](https://github.com/openmv/openmv-ide)
> - **官方下载**：[openmv.io/pages/download](https://openmv.io/pages/download)
>
> 如果不需要免 Key 注册提示，建议直接使用官方原版；Key 用于支持 OpenMV 开源生态，如有能力请支持正版。其余功能与本仓库构建一致。

## 下载量趋势

<img src="stats/downloads.svg" alt="累计下载量趋势" width="100%">

累计下载量由 GitHub Actions 每天自动统计（全部 Releases 附件合计），历史快照保存在 [`stats/downloads.json`](stats/downloads.json)，曲线自 2026-12-17 起记录。

## 工作方式

```
schedule（每 2 天 UTC 18:00 / 北京时间 02:00）
 或 workflow_dispatch（可勾选 force 强制重编）
        │
        ▼
  check：git ls-remote 获取 openmv-ide master 最新 commit
        │  已存在 tag=upstream-<sha7> 的 Release？── 是 → 跳过
        ▼
  build（windows-2022）
        ├─ 递归检出官方源码（含 qt-creator 等子模块）
        ├─ scripts/disable_key_prompt.py 打补丁：去掉自动弹出的 Key 提示
        ├─ scripts/patch_update_url.py 打补丁：自动更新检查/下载改到本仓库
        ├─ scripts/resolve_qt_config.py 从上游 CI 读取 Qt 版本/模块/工具配置
        ├─ jurplel/install-qt-action 安装 Qt（win64_mingw）
        └─ python make.py --no-sign-application --no-sign-installer --build-zip
           （一次产出 exe 安装包 + 免安装 zip）
        ▼
  release：创建 / 更新 Release，并更新仓库根目录 version.txt
```

## 补丁做了什么

### 1. 去掉 Key 提示（`scripts/disable_key_prompt.py`）

官方连接流程在 `qt-creator/src/plugins/openmv/openmvpluginconnect.cpp` 中查询设备注册状态，未注册时执行：

```cpp
QTimer::singleShot(0, this, [this, board, id, vendor] { registerOpenMVCam(board, id, vendor); });
```

随后 `registerOpenMVCam()` 会连续弹出 3 个 “Unregistered OpenMV Cam Detected” 提示框。

脚本只把这个 `QTimer::singleShot(...)` 调用包进 `/* ... */` 注释；状态栏的 `Unregistered` 标记、手动注册按钮和注册对话框保持不变。

### 2. 自动更新指向本仓库（`scripts/patch_update_url.py`）

官方 `qt-creator/src/plugins/openmv/openmvplugin.cpp` 启动时请求官方版本文件并弹出 “Update Available”，点 Download 打开 `https://openmv.io/pages/download`。脚本把两处地址替换为：

| 用途 | 官方地址 | 本仓库地址 |
| --- | --- | --- |
| 版本检查 | `https://raw.githubusercontent.com/openmv/openmv-ide-version/main/openmv-ide-version.txt` | `https://raw.githubusercontent.com/daitcl/openmv-ide/main/version.txt` |
| 下载按钮 | `https://openmv.io/pages/download` | `https://github.com/daitcl/openmv-ide/releases/latest` |

- 仓库根目录的 `version.txt` 保存最近一次构建的 IDE 版本号，由 release job 发布成功后自动提交更新；
- 已安装的旧版本启动时读取该文件，若本仓库版本更新就提示升级，点 Download 跳到本仓库 `releases/latest`。

两个脚本都是幂等的；若上游重构导致匹配不到，脚本会直接报错让 CI 失败，不会悄悄产出未打补丁的安装包。

## 下载与安装

> 📌 **本仓库是非官方构建**：原版仓库为 [openmv/openmv-ide](https://github.com/openmv/openmv-ide)，官方下载地址为 [openmv.io/pages/download](https://openmv.io/pages/download)。

打开本仓库 **Releases**，取最新一条（`upstream-<sha7>`）：

| 文件 | 说明 |
| --- | --- |
| `openmv-ide-windows-<版本>.exe` | Windows 安装包（Qt Installer Framework，未签名） |
| `openmv-ide-windows-<版本>.zip` | 免安装压缩包：解压后以管理员身份运行 `setup.cmd` 安装驱动，再运行 `bin\openmvide.exe` |
| `SHA256SUMS.txt` | SHA-256 校验值 |

- 构建**未做代码签名**（签名需要 OpenMV 的证书），首次运行 SmartScreen 会提示“已保护你的电脑”，点“更多信息 → 仍要运行”即可。
- 如果 Windows 11 的“智能应用控制（Smart App Control）”处于开启状态，系统会拒绝加载未签名的 DLL，可能被直接拦截；便携版同样会受影响。
- 免 Key 提示补丁的效果：连接未注册设备不再自动弹 Key 注册提示框（状态栏仍显示 Unregistered，可手动注册）。

## 手动触发

**Actions → Build OpenMV IDE (No Key Prompt) → Run workflow**：

| 输入 | 说明 |
| --- | --- |
| `force` | 不勾选：仅当该版本尚未发布时才编译；勾选：即使已发布过也重新编译，并覆盖同名 Release 的附件与说明 |

同一时间只运行一个构建，重复触发会排队。

## 仓库结构

| 路径 | 作用 |
| --- | --- |
| `.github/workflows/build.yml` | 每 2 天检测官方 master 新提交并编译发布，同步 `version.txt` |
| `version.txt` | 供已安装 IDE 检查自动更新用的版本号（最近一次 master 构建，由 workflow 自动写入） |
| `scripts/disable_key_prompt.py` | 去除自动弹出 Key 提示的补丁脚本（幂等、失败即报错） |
| `scripts/patch_update_url.py` | 把自动更新检查 / 下载链接改到本仓库的补丁脚本（幂等） |
| `scripts/resolve_qt_config.py` | 从上游 `.github/workflows/main.yml` 读取 Windows Qt 配置，读不到时回退内置默认值 |
| `scripts/make_release_notes.py` | 生成中英双语 Release 说明（含官方更新说明）与标题 |
| `scripts/official_notes_zh.json` | 官方更新说明的中文翻译（按英文原文 SHA-256 匹配） |
| `scripts/track_downloads.py` | 抓取 Release 累计下载量并重绘趋势曲线 |
| `stats/downloads.json` | 每日累计下载量快照数据 |
| `stats/downloads.svg` | README 中展示的下载量趋势曲线 |
| `.github/workflows/downloads.yml` | 每天自动更新下载量快照并提交 |
| `LICENSE` | GPL-3.0 许可证 |

## 本地复现

想在自己电脑上一步步手工编译打包的，看这篇教程：<https://www.daitcc.top/posts/822fa52c/>。下面是最简命令版本（Qt 与源码需在同一盘或 Qt 装在 `%USERPROFILE%\Qt`，且需 Git 的 Unix 工具在 PATH 中）：

```bash
git clone --recursive https://github.com/openmv/openmv-ide.git
cd openmv-ide
python ../path/to/scripts/disable_key_prompt.py qt-creator/src/plugins/openmv
python ../path/to/scripts/patch_update_url.py qt-creator/src/plugins/openmv

# Qt 配置（与上游 CI 一致，也可复制仓库到本地后运行 resolve_qt_config.py 得到）：
#   Qt 6.12.0  win64_mingw  dir=C:\Users\<用户名>
#   modules: qtimageformats qtserialport qt5compat qthttpserver
#   tools:   tools_cmake tools_ifw tools_ninja tools_mingw1310

python make.py --no-sign-application --no-sign-installer --build-zip
# 产物在 build/ 下：
#   openmv-ide-windows-<版本>.exe   安装包
#   openmv-ide-windows-<版本>.zip   免安装包
```

## 注意事项

- GitHub 会在公开仓库 60 天无活动后自动停用 `schedule` 定时工作流；重新手动运行一次即可恢复，或偶尔提交一次变更。
- 上游升级 Qt 或调整目录结构时：Qt 配置会自动从上游 CI 同步；补丁脚本若匹配失败会报错，按提示更新对应脚本中的匹配规则即可。
- 构建耗时约 40–60 分钟（windows-2022 标准 runner），Release 附件（exe 约 1.97 GB）已接近 GitHub 单文件 2 GiB 上限，若未来超限需要另寻分发方式。
- 未签名构建仅建议个人学习 / 开发使用。

## 许可证

本项目基于 [openmv/openmv-ide](https://github.com/openmv/openmv-ide) 构建，补丁与构建脚本同样以 [GPL-3.0](LICENSE) 许可证发布。

---

### 🔗 来找我

- **CSDN**：[daitcl的博客](https://blog.csdn.net/qq_39538318) — CSDN 技术文章和教程
- **GitHub**：[@daitcl](https://github.com/daitcl) — 个人代码仓库（**Gitee / GitCode** 同名同步）
- **爱发电**：[爱发电主页](https://ifdian.net/a/daitcc) — 欢迎支持、分享或合作
- **个人主页**：[daitcc.top](https://www.daitcc.top) — 个人主页、技术文章和教程
- **邮箱**：daitcctop@163.com — 欢迎交流、指正或闲聊
- **微信公众号**：扫一扫下方二维码，关注公众号获取更新推送

<p align="center">
  <img src="https://raw.gitcode.com/daitcl/picgo/raw/main/wechat_qrcode.jpg" alt="微信公众号二维码" width="150" />
</p>

### ☕ 支持与鼓励

> 如果这个项目对你有所帮助，或者单纯想请我喝杯咖啡，可以通过下方的 **爱发电** 或者 **支付宝 / 微信赞赏码** 来支持我持续创作。每一份鼓励都是我持续创作的动力。

- **爱发电**：[赞助作者](https://ifdian.net/a/daitcc) — 点击链接即可支持
- **支付宝赞赏**：扫一扫下方二维码
- **微信赞赏**：扫一扫下方二维码

<p align="center">
  <img src="https://raw.gitcode.com/daitcl/picgo/raw/main/ifdian.png" alt="爱发电" width="150" />
</p>

<p align="center">
  <img src="https://raw.gitcode.com/daitcl/picgo/raw/main/alipay.png" alt="支付宝收款码" width="150" />
</p>

<p align="center">
  <img src="https://raw.gitcode.com/daitcl/picgo/raw/main/wechatpay.png" alt="微信赞赏码" width="150" />
</p>

> “独行快，众行远。” 感谢你的每一次阅读、点赞和分享。
> 期待在技术道路上，与你并肩前行。
