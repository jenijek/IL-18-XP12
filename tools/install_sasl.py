#!/usr/bin/env python3
"""Install the free SASL3 runtime into the Il-18 aircraft plugin.

Usage (from the aircraft folder IL-18-XP12):
    python tools/install_sasl.py SASL-v3.23.3.zip

Download the archive from https://1-sim.aero (section "SASL v3", X-Plane 11-12).
What is copied into plugins/il-18/:
    64/  liblinux/  data/api/  data/init/  data/components/  License  version.txt (if present)
plus, only if missing in our project: data/modules/configuration/widgetResources/ (SASL developer
widget fonts) and data/modules/configuration/configuration.ini (created from SASL's example with the
Il-18 project id/name). Our own code in data/modules/ is never overwritten. The previous runtime is moved to
plugins/il-18/_sasl_backup_<date>/ first (rollback = move it back).
"""
import sys, os, re, zipfile, shutil, tempfile, time

RUNTIME_DIRS = ["64", "liblinux", "data/api", "data/init", "data/components"]
RUNTIME_FILES = ["License", "License.txt", "version.txt", "changelog.txt", "functions.txt"]

def find_root(tmp):
    """Folder in the archive that contains 64/<os>.xpl (the SASL plugin root)."""
    for r, ds, fs in os.walk(tmp):
        if os.path.basename(r) == "64" and any(f.endswith(".xpl") for f in fs):
            return os.path.dirname(r)
    return None

def main():
    if len(sys.argv) != 2:
        print(__doc__); sys.exit(1)
    zpath = os.path.abspath(sys.argv[1])
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    dst = os.path.join(here, "plugins", "il-18")
    if not os.path.isdir(os.path.join(dst, "data", "modules")):
        sys.exit("plugins/il-18/data/modules not found - run from the IL-18-XP12 folder")
    tmp = tempfile.mkdtemp(prefix="sasl_")
    try:
        with zipfile.ZipFile(zpath) as z:
            for n in z.namelist():                      # refuse paths escaping the temp dir
                p = os.path.normpath(os.path.join(tmp, n))
                if not p.startswith(tmp): sys.exit("bad path in archive: " + n)
            z.extractall(tmp)
        root = find_root(tmp)
        if not root: sys.exit("no 64/*.xpl in the archive - is this the SASL3 zip?")
        backup = os.path.join(dst, "_sasl_backup_" + time.strftime("%Y%m%d_%H%M%S"))
        os.makedirs(backup)
        for d in RUNTIME_DIRS:
            if os.path.exists(os.path.join(dst, d)):
                os.makedirs(os.path.dirname(os.path.join(backup, d)), exist_ok=True)
                shutil.move(os.path.join(dst, d), os.path.join(backup, d))
        for f in RUNTIME_FILES:
            if os.path.exists(os.path.join(dst, f)):
                shutil.move(os.path.join(dst, f), os.path.join(backup, f))
        copied = []
        for d in RUNTIME_DIRS:
            s = os.path.join(root, d)
            if os.path.isdir(s):
                shutil.copytree(s, os.path.join(dst, d)); copied.append(d + "/")
        for f in RUNTIME_FILES:
            s = os.path.join(root, f)
            if os.path.isfile(s):
                shutil.copy2(s, os.path.join(dst, f)); copied.append(f)
        # SASL-owned resources inside data/modules/configuration: add only what is missing
        cfg_dst = os.path.join(dst, "data", "modules", "configuration")
        os.makedirs(cfg_dst, exist_ok=True)
        wr_src = os.path.join(root, "data", "modules", "configuration", "widgetResources")
        wr_dst = os.path.join(cfg_dst, "widgetResources")
        if os.path.isdir(wr_src):
            os.makedirs(wr_dst, exist_ok=True)
            for f in os.listdir(wr_src):
                if not os.path.exists(os.path.join(wr_dst, f)):
                    shutil.copy2(os.path.join(wr_src, f), os.path.join(wr_dst, f)); copied.append("configuration/widgetResources/" + f)
        ini = os.path.join(cfg_dst, "configuration.ini")
        ex = os.path.join(root, "data", "modules", "configuration", "configurationExample.ini")
        if not os.path.exists(ini) and os.path.exists(ex):
            txt = open(ex, encoding="utf-8").read().replace("\r\n", "\n")
            txt = re.sub(r"(?m)^(\s*)id=0\s*$", r"\g<1>id=1818", txt)
            txt = re.sub(r"(?m)^(\s*)name=Example\s*$", r"\g<1>name=Il-18", txt)
            open(ini, "w", encoding="utf-8", newline="\n").write(txt); copied.append("configuration/configuration.ini (new)")
        if not os.listdir(backup): os.rmdir(backup)
        missing = [d for d in RUNTIME_DIRS if not os.path.isdir(os.path.join(dst, d)) and d != "liblinux"]
        print("installed:", ", ".join(copied))
        ver = os.path.join(dst, "version.txt")
        if os.path.exists(ver): print(open(ver, encoding="utf-8", errors="replace").read().strip())
        if missing: print("WARNING: not in this archive:", ", ".join(missing))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
