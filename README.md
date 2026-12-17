# OpenMV IDE 免 Key 提示自动构建

自动跟踪官方 [openmv/openmv-ide](https://github.com/openmv/openmv-ide) 源码，打一个极小的补丁去掉连接未注册设备时自动弹出的 Key 注册提示框，用 GitHub Actions 编译 Windows 安装包，并自动发布到本仓库的 Releases。

> 非官方构建，与 OpenMV 团队无关。补丁只注释了自动弹框的那一行调用，其余功能与官方一致；Key 用于支持 OpenMV 开源生态，如有能力请支持正版。

## 工作方式

```
schedule（每天 UTC 18:00 / 北京时间 02:00）
        │
        ▼
  check：git ls-remote 获取 openmv-ide master 最新 commit
        │  已存在 tag=upstream-<sha7> 的 Release？── 是 → 跳过
        │  （workflow_dispatch 勾选 force 可强制重编）
        ▼
  build（windows-2022）
        ├─ 递归检出官方源码（含 qt-creator 等子模块）
        ├─ scripts/disable_key_prompt.py 打补丁
        ├─ scripts/resolve_qt_config.py 从上游 CI 读取 Qt 版本/模块/工具配置
        ├─ jurplel/install-qt-action 安装 Qt（win64_mingw）
        └─ python make.py --no-sign-application --no-sign-installer --build-zip
        ▼
  release：创建 / 更新 Release，上传安装包、免安装 zip 和 SHA256SUMS.txt
```

第一次推送仓库后不会自动开始，请到 **Actions → Build OpenMV IDE (No Key Prompt) → Run workflow** 手动跑一次。

## 补丁做了什么

官方连接流程在 `qt-creator/src/plugins/openmv/openmvpluginconnect.cpp` 中查询设备注册状态，未注册时执行：

```cpp
QTimer::singleShot(0, this, [this, board, id, vendor] { registerOpenMVCam(board, id, vendor); });
```

随后 `registerOpenMVCam()` 会连续弹出 3 个 “Unregistered OpenMV Cam Detected” 提示框。

`scripts/disable_key_prompt.py` 只把这个 `QTimer::singleShot(...)` 调用包进 `/* ... */` 注释；状态栏的 `Unregistered` 标记、手动注册按钮和注册对话框保持不变。脚本是幂等的；若上游重构导致匹配不到，脚本会直接报错让 CI 失败，不会悄悄产出未打补丁的安装包。

## 下载与安装

打开本仓库 **Releases**，取最新一条 `upstream-<sha7>`：

| 文件 | 说明 |
| --- | --- |
| `openmv-ide-windows-<版本>.exe` | Windows 安装包（Qt Installer Framework，未签名） |
| `openmv-ide-windows-<版本>.zip` | 免安装包：解压后以管理员身份运行 `setup.cmd` 安装驱动，再运行 `bin\openmvide.exe` |
| `SHA256SUMS.txt` | SHA-256 校验值 |

- 构建**未做代码签名**（签名需要 OpenMV 的证书），首次运行 SmartScreen 会提示“已保护你的电脑”，点“更多信息 → 仍要运行”即可。
- 如果 Windows 11 的“智能应用控制（Smart App Control）”处于开启状态，系统会拒绝加载未签名的 DLL，可能被直接拦截；便携版同样会受影响。
- 新版 OpenMV IDE 的注册提示只在“服务器返回设备未注册”时出现；联网正常时连接未注册设备就会触发，本补丁去掉了这一步的自动弹框。

## 手动触发 / 强制重编

**Actions → Build OpenMV IDE (No Key Prompt) → Run workflow**：

- 不勾选 `force`：仅当上游有新提交、且还没有对应 Release 时才编译。
- 勾选 `force`：即使该提交已发布过也重新编译，并覆盖同名 Release 的附件与说明。

## 仓库结构

| 路径 | 作用 |
| --- | --- |
| `.github/workflows/build.yml` | 定时检测、编译、发布 |
| `scripts/disable_key_prompt.py` | 去除自动弹出 Key 提示的补丁脚本（幂等、失败即报错） |
| `scripts/resolve_qt_config.py` | 从上游 `.github/workflows/main.yml` 读取 Windows Qt 配置，读不到时回退内置默认值 |
| `scripts/make_release_notes.py` | 生成 Release 说明与标题 |

## 本地复现

```bash
git clone --recursive https://github.com/openmv/openmv-ide.git
cd openmv-ide
python ../path/to/scripts/disable_key_prompt.py qt-creator/src/plugins/openmv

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
- 上游升级 Qt 或调整目录结构时：Qt 配置会自动从上游 CI 同步；补丁脚本若匹配失败会报错，按提示更新 `scripts/disable_key_prompt.py` 中的正则可。
- 构建耗时约 30–60 分钟（windows-2022 标准 runner），每次成功构建会保留一个 `upstream-<sha7>` 的 Release，便于回溯任意历史版本。
- 未签名构建仅建议个人学习 / 开发使用。