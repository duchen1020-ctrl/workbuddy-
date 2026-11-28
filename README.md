# WorkBuddy 自动更新开关

禁止 / 恢复 WorkBuddy 桌面端的自动更新。每种方式都提供**禁止**和**恢复**两个脚本：

| 方式 | 禁止 | 恢复 |
|---|---|---|
| Python（推荐） | `disable_workbuddy_update.py` | `restore_workbuddy_update.py` |
| Bat（无需 Python） | `disable-workbuddy-update.bat` | `restore-workbuddy-update.bat` |

两种方式功能一致，任选其一。

## 原理

采用**零代码修改**方案：不改动程序文件（app.asar），仅通过以下外部措施阻断更新：

1. 还原被旧版脚本改坏的 `app.asar`（从 `.updatebak` 备份恢复，保证软件可正常启动）
2. 写入用户配置开关 `startupForceAutoUpdate = false`
3. 将更新源指向本地黑洞 `http://127.0.0.1:9`
4. 清理旧版本可能写入的 `hosts` 屏蔽（**不再屏蔽域名**，避免影响积分、任务等非更新功能）
5. 将已下载的 `WorkBuddy-Setup-*.exe` 缓存包改名为 `.disabled`
6. 将更新器 `installer.exe` 改名为 `installer.exe.disabled`
7. 禁用名称含 WorkBuddy 的计划任务

恢复脚本会完整回滚上述所有措施。

## 用法

### 方式一：Bat（无需安装 Python）

双击运行即可：

```bat
disable-workbuddy-update.bat
```

恢复：

```bat
restore-workbuddy-update.bat
```

### 方式二：Python

环境：Windows + Python 3。

```bat
python disable_workbuddy_update.py
```

恢复：

```bat
python restore_workbuddy_update.py
```

运行后按提示重启 WorkBuddy 生效。

如果系统没有 Python，也可以使用 WorkBuddy 自带的 Python：

```bat
"%USERPROFILE%\.workbuddy\binaries\python\versions\3.13.12\python.exe" disable_workbuddy_update.py
```

版本号可能不同，请按实际目录调整。

## 说明

- 脚本会自动从注册表和标准安装路径发现 WorkBuddy 安装目录，不使用任何硬编码的个人路径
- 所有配置修改都会先备份为 `.bak` / `.updatebak`
- 脚本**不会**屏蔽任何域名，积分、任务、登录等功能不受影响
- 若运行过旧版脚本导致积分领取报 `ECONNREFUSED 127.0.0.1:443`，重新运行本脚本会自动清理 `hosts` 中的旧屏蔽行（带 `WorkBuddyUpdateBlock` 标记），无需手动处理

## 许可

MIT License，详见 [LICENSE](LICENSE)。

上传 GitHub 前，请把 `LICENSE` 中的 `[YOUR_NAME]` 替换为你的名字或 GitHub 用户名。

## 免责声明

本工具仅用于个人本地环境管理软件更新行为。使用前请自行评估影响，并保留好备份。
