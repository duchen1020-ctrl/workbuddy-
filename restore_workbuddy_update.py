#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WorkBuddy 自动更新恢复工具
还原禁用脚本的所有措施：配置、更新源、hosts、缓存包、更新器、计划任务。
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

TOTAL = 6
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


def step_config():
    root = Path(os.environ.get("USERPROFILE", "")) / ".workbuddy"
    changed = 0
    for f in [root / "settings.json", root / "app" / "app-config.json"]:
        if not f.is_file():
            continue
        try:
            with open(f, "r", encoding="utf-8-sig") as fp:
                data = json.load(fp)
            data["startupForceAutoUpdate"] = True
            data["startupForceAutoUpdateSystemDefault"] = True
            with open(f, "w", encoding="utf-8") as fp:
                json.dump(data, fp, ensure_ascii=False, indent=2)
            changed += 1
        except Exception:
            pass
    return changed


def step_endpoint():
    root = Path(os.environ.get("USERPROFILE", "")) / ".workbuddy"
    ep = root / "cache" / "update-endpoint.json"
    bak = Path(str(ep) + ".bak")
    if bak.is_file():
        try:
            shutil.copy2(bak, ep)
            return True
        except Exception:
            pass
    return False


def step_files(dirs):
    n = 0
    for inst in dirs:
        pf = Path(inst) / "resources" / "app.asar.unpacked" / "cli" / "product.json"
        pb = Path(str(pf) + ".bak")
        if pf.is_file() and pb.is_file():
            try:
                shutil.copy2(pb, pf)
                n += 1
            except Exception:
                pass
        asar = Path(inst) / "resources" / "app.asar"
        abak = Path(str(asar) + ".updatebak")
        if asar.is_file() and abak.is_file():
            try:
                shutil.copy2(abak, asar)
            except Exception:
                pass
    return n


def step_hosts():
    hosts = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "drivers" / "etc" / "hosts"
    try:
        with open(hosts, "r", encoding="utf-8", errors="ignore", newline="") as fp:
            content = fp.read()
        if MARK not in content:
            return False
        # 按实际换行拆分，只删除含标记的行，保留其余行原样
        parts = content.splitlines(keepends=True)
        kept = [ln for ln in parts if MARK not in ln]
        out = "".join(kept)
        with open(hosts, "w", encoding="utf-8", newline="") as fp:
            fp.write(out)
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
        for f in d.glob("WorkBuddy-Setup-*.exe.disabled"):
            orig = Path(str(f).replace(".disabled", ""))
            if not orig.exists():
                try:
                    f.rename(orig)
                    n += 1
                except Exception:
                    pass
    return n


def step_updater():
    local = os.environ.get("LOCALAPPDATA", "")
    exe = Path(local) / "@genieworkbuddy-desktop-updater" / "installer.exe"
    dis = Path(str(exe) + ".disabled")
    if dis.is_file() and not exe.is_file():
        try:
            dis.rename(exe)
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
                    ["schtasks", "/Change", "/TN", name, "/Enable"],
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
    print("WorkBuddy 自动更新恢复工具")
    print("=" * 54)

    log(1, "还原配置开关")
    n = step_config()
    log(1, "配置开关完成", "%d 个文件" % n)

    log(2, "还原更新源")
    ok = step_endpoint()
    log(2, "更新源还原", "完成" if ok else "无备份，跳过")

    log(3, "查找安装目录并还原文件")
    dirs = find_install_dirs()
    n = step_files(dirs)
    log(3, "文件还原完成", "发现 %d 个安装目录，还原 %d 个产品配置" % (len(dirs), n))

    log(4, "解除 hosts 屏蔽")
    ok = step_hosts()
    log(4, "hosts 处理", "已解除" if ok else "无需处理")

    log(5, "还原缓存安装包和更新器")
    n = step_cache()
    u = step_updater()
    log(5, "还原完成", "%d 个缓存包，更新器 %s" % (n, "已还原" if u else "无需处理"))

    log(6, "启用计划任务")
    n = step_tasks()
    log(6, "计划任务完成", "%d 个" % n)

    print()
    print("恢复成功")
    print("请重启 WorkBuddy 使配置生效")
    input("按回车键退出...")


if __name__ == "__main__":
    main()
