#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WorkBuddy 自动更新禁用工具 —— 零代码修改方案
不修改任何程序代码，仅通过配置/网络/文件措施阻断更新，软件可正常启动。
"""
import os
import sys
import json
import shutil
import subprocess
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TOTAL = 7
BLACKHOLE = "http://127.0.0.1:9"
MARK = "WorkBuddyUpdateBlock"


def log(step, message, detail=""):
    line = "[%d/%d] %s" % (step, TOTAL, message)
    if detail:
        line += "  -  " + detail
    print(line, flush=True)


def find_install_dirs():
    dirs = []
    try:
        import winreg
        roots = [
            (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        ]
        for hive, base in roots:
            try:
                with winreg.OpenKey(hive, base) as key:
                    i = 0
                    while True:
                        try:
                            sub = winreg.EnumKey(key, i)
                            i += 1
                        except OSError:
                            break
                        try:
                            with winreg.OpenKey(key, sub) as sk:
                                loc, _ = winreg.QueryValueEx(sk, "InstallLocation")
                                if loc and "workbuddy" in str(loc).lower():
                                    dirs.append(str(loc))
                        except OSError:
                            continue
            except OSError:
                continue
    except Exception:
        pass

    local = os.environ.get("LOCALAPPDATA", "")
    dirs += [
        os.path.join(local, "Programs", "WorkBuddy") if local else "",
        r"C:\Program Files\WorkBuddy",
        r"C:\Program Files (x86)\WorkBuddy",
    ]

    seen, out = set(), []
    for d in dirs:
        if not d:
            continue
        p = Path(d)
        k = str(p).lower()
        if p.is_dir() and k not in seen:
            seen.add(k)
            out.append(str(p))
    return out


def step_repair(dirs):
    """从 .updatebak 还原被旧脚本改坏的 asar（不修改代码）"""
    fixed = 0
    for inst in dirs:
        asar = Path(inst) / "resources" / "app.asar"
        bak = Path(str(asar) + ".updatebak")
        if bak.is_file() and asar.is_file():
            try:
                shutil.copy2(bak, asar)
                fixed += 1
            except Exception:
                pass
    return fixed


def step_config():
    root = Path(os.environ.get("USERPROFILE", "")) / ".workbuddy"
    changed = 0
    for f in [root / "settings.json", root / "app" / "app-config.json"]:
        try:
            f.parent.mkdir(parents=True, exist_ok=True)
            data = {}
            if f.is_file() and f.stat().st_size > 0:
                with open(f, "r", encoding="utf-8-sig") as fp:
                    data = json.load(fp)
            data["startupForceAutoUpdate"] = False
            data["startupForceAutoUpdateSystemDefault"] = False
            with open(f, "w", encoding="utf-8") as fp:
                json.dump(data, fp, ensure_ascii=False, indent=2)
            changed += 1
        except Exception:
            pass
    return changed


def step_endpoint(dirs):
    root = Path(os.environ.get("USERPROFILE", "")) / ".workbuddy"
    ep = root / "cache" / "update-endpoint.json"
    try:
        ep.parent.mkdir(parents=True, exist_ok=True)
        bak = Path(str(ep) + ".bak")
        if ep.is_file() and not bak.exists():
            shutil.copy2(ep, bak)
        with open(ep, "w", encoding="utf-8") as fp:
            json.dump({"endpoint": BLACKHOLE}, fp)
    except Exception:
        pass

    n = 0
    for inst in dirs:
        pf = Path(inst) / "resources" / "app.asar.unpacked" / "cli" / "product.json"
        if not pf.is_file():
            continue
        try:
            with open(pf, "r", encoding="utf-8-sig") as fp:
                data = json.load(fp)
            updates = data.get("updates")
            if isinstance(updates, dict):
                updates["startupForceAutoUpdate"] = False
                updates["endpoint"] = BLACKHOLE
                bak = Path(str(pf) + ".bak")
                if not bak.exists():
                    shutil.copy2(pf, bak)
                with open(pf, "w", encoding="utf-8") as fp:
                    json.dump(data, fp, ensure_ascii=False, indent=2)
                n += 1
        except Exception:
            pass
    return n


def step_hosts():
    """清理旧版本写入的 hosts 屏蔽（不再新增屏蔽，避免影响积分等非更新功能）。"""
    hosts = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "drivers" / "etc" / "hosts"
    try:
        with open(hosts, "r", encoding="utf-8", errors="ignore", newline="") as fp:
            content = fp.read()
        if MARK not in content:
            return False
        parts = content.splitlines(keepends=True)
        kept = [ln for ln in parts if MARK not in ln]
        with open(hosts, "w", encoding="utf-8", newline="") as fp:
            fp.write("".join(kept))
        return True
    except Exception:
        return False


def step_cache():
    tmp = os.environ.get("TEMP", "")
    n = 0
    for name in ["workbuddy-update-x64-workbuddy", "workbuddy-update-arm64-workbuddy"]:
        d = Path(tmp) / name
        if not d.is_dir():
            continue
        for f in d.glob("WorkBuddy-Setup-*.exe"):
            dis = Path(str(f) + ".disabled")
            if not dis.exists():
                try:
                    f.rename(dis)
                    n += 1
                except Exception:
                    pass
    return n


def step_updater():
    local = os.environ.get("LOCALAPPDATA", "")
    exe = Path(local) / "@genieworkbuddy-desktop-updater" / "installer.exe"
    dis = Path(str(exe) + ".disabled")
    if exe.is_file() and not dis.exists():
        try:
            exe.rename(dis)
            return True
        except Exception:
            pass
    return False


def step_tasks():
    try:
        out = subprocess.run(
            ["schtasks", "/Query", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=40,
        ).stdout
        n = 0
        for line in out.splitlines():
            if "workbuddy" not in line.lower():
                continue
            name = line.split(",")[0].strip().strip('"')
            if not name:
                continue
            try:
                subprocess.run(
                    ["schtasks", "/Change", "/TN", name, "/Disable"],
                    capture_output=True, timeout=15,
                )
                n += 1
            except Exception:
                pass
        return n
    except Exception:
        return 0


def main():
    print("=" * 54)
    print("WorkBuddy 自动更新禁用工具（零代码修改）")
    print("=" * 54)

    log(1, "检查并修复主程序", "还原旧脚本改坏的 asar")
    dirs = find_install_dirs()
    fixed = step_repair(dirs)
    log(1, "主程序处理完成", "发现 %d 个安装目录，修复 %d 个" % (len(dirs), fixed))

    log(2, "设置配置开关")
    n = step_config()
    log(2, "配置开关完成", "%d 个文件" % n)

    log(3, "阻断更新源")
    m = step_endpoint(dirs)
    log(3, "更新源阻断完成", "%d 个产品配置" % m)

    log(4, "清理旧版 hosts 屏蔽（保障积分等功能正常）")
    ok = step_hosts()
    log(4, "hosts 处理", "已清理旧屏蔽" if ok else "无需处理")

    log(5, "禁用缓存安装包")
    n = step_cache()
    log(5, "缓存包处理完成", "%d 个" % n)

    log(6, "禁用更新器")
    ok = step_updater()
    log(6, "更新器处理", "已禁用" if ok else "无需处理")

    log(7, "禁用计划任务")
    n = step_tasks()
    log(7, "计划任务处理完成", "%d 个" % n)

    print()
    print("关闭成功")
    print("请重启 WorkBuddy 使配置生效")
    input("按回车键退出...")


if __name__ == "__main__":
    main()
