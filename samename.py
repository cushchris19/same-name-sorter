#!/usr/bin/env python3
"""
Same Name Sorter — find files that share a name, give each a unique name,
and optionally gather/sort them into one folder.

GUI:  samename            (needs python3-tk)
CLI:  samename --cli PATH [options]      (preview only)
      samename --cli PATH [options] --apply
      samename --undo
"""
import argparse
import json
import os
import shutil
import sys
import time
from collections import defaultdict
from pathlib import Path

APP_NAME = "Same Name Sorter"
STATE_DIR = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "samename"

STYLES = {
    "number": 'Number      photo (1).jpg',
    "folder": 'Folder name photo - Vacation.jpg',
    "date":   'Date        photo 2024-05-01 10.22.13.jpg',
}
ORDERS = {
    "oldest":  "Oldest first",
    "newest":  "Newest first",
    "largest": "Largest first",
    "path":    "Path A→Z",
}
MODES = {"inplace": "Rename in place", "move": "Move into folder", "copy": "Copy into folder"}


# ─────────────────────────── core logic ───────────────────────────

def _inside(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def scan(root, recursive=True, ignore_case=False, include_hidden=False, exclude=None):
    """Return {name_key: [Path, ...]} for every regular file under root."""
    root = Path(root).expanduser().resolve()
    exclude = Path(exclude).expanduser().resolve() if exclude else None
    groups = defaultdict(list)
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath)
        if exclude and _inside(here, exclude):
            dirnames[:] = []
            continue
        if not include_hidden:
            dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        dirnames.sort()
        for f in sorted(filenames):
            if not include_hidden and f.startswith("."):
                continue
            p = here / f
            if p.is_symlink() or not p.is_file():
                continue
            groups[f.lower() if ignore_case else f].append(p)
        if not recursive:
            break
    return groups


def _split(name):
    p = Path(name)
    return (p.stem, p.suffix) if p.suffix else (name, "")


def _styled_name(path: Path, i: int, style: str) -> str:
    stem, ext = _split(path.name)
    if style == "folder":
        return f"{stem} - {path.parent.name or 'root'}{ext}"
    if style == "date":
        ts = time.strftime("%Y-%m-%d %H.%M.%S", time.localtime(path.stat().st_mtime))
        return f"{stem} {ts}{ext}"
    return f"{stem} ({i}){ext}"


def _sort(files, order):
    if order == "newest":
        return sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)
    if order == "largest":
        return sorted(files, key=lambda p: p.stat().st_size, reverse=True)
    if order == "path":
        return sorted(files, key=lambda p: str(p).lower())
    return sorted(files, key=lambda p: p.stat().st_mtime)


def build_plan(groups, mode="inplace", dest=None, by_type=False, style="number",
               order="oldest", keep_first=True, ignore_case=False):
    """
    Return a list of (src, dst) moves. Only files that change are included.
    In-place mode touches only names that occur more than once; move/copy mode
    takes every scanned file into the destination, renaming clashes.
    """
    if mode != "inplace" and not dest:
        raise ValueError("A destination folder is needed for move/copy.")
    dest = Path(dest).expanduser().resolve() if dest else None
    norm = (lambda n: n.lower()) if ignore_case else (lambda n: n)
    taken = {}

    def taken_in(d: Path):
        if d not in taken:
            taken[d] = {norm(x.name) for x in d.iterdir()} if d.is_dir() else set()
        return taken[d]

    def target_dir(p: Path) -> Path:
        if mode == "inplace":
            return p.parent
        return dest / (p.suffix[1:].lower() or "no-extension") if by_type else dest

    def unique(name, used):
        if norm(name) not in used:
            return name
        stem, ext = _split(name)
        n = 2
        while norm(f"{stem} ({n}){ext}") in used:
            n += 1
        return f"{stem} ({n}){ext}"

    plan = []
    for key in sorted(groups):
        files = groups[key]
        dup = len(files) > 1
        if mode == "inplace" and not dup:
            continue
        for idx, p in enumerate(_sort(files, order)):
            first = idx == 0
            if mode == "inplace" and keep_first and first:
                continue  # stays exactly where it is
            d = target_dir(p)
            used = taken_in(d)
            if not dup or (keep_first and first):
                cand = p.name
            else:
                cand = _styled_name(p, idx if keep_first else idx + 1, style)
            name = unique(cand, used)
            used.add(norm(name))
            if d / name != p:
                plan.append((p, d / name))
    return plan


def apply_plan(plan, mode="inplace", progress=None):
    """Execute the plan, write an undo log, return (done, errors, log_path)."""
    op = "copy" if mode == "copy" else "move"
    done, errors = [], []
    for n, (src, dst) in enumerate(plan, 1):
        try:
            if dst.exists():
                raise FileExistsError(f"{dst} already exists")
            dst.parent.mkdir(parents=True, exist_ok=True)
            if op == "copy":
                shutil.copy2(src, dst)
            else:
                shutil.move(str(src), str(dst))
            done.append({"op": op, "src": str(src), "dst": str(dst)})
        except Exception as e:  # keep going, report at the end
            errors.append(f"{src}: {e}")
        if progress:
            progress(n, len(plan))
    log_path = None
    if done:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        log_path = STATE_DIR / f"log-{time.strftime('%Y%m%d-%H%M%S')}-{time.time_ns() % 10**9:09d}.json"
        log_path.write_text(json.dumps(done, indent=1))
    return done, errors, log_path


def latest_log():
    logs = sorted(STATE_DIR.glob("log-*.json")) if STATE_DIR.is_dir() else []
    return logs[-1] if logs else None


def undo_last():
    """Reverse the most recent apply. Returns (undone, errors, log_path)."""
    log = latest_log()
    if not log:
        return 0, ["Nothing to undo."], None
    entries = json.loads(log.read_text())
    undone, errors = 0, []
    for e in reversed(entries):
        src, dst = Path(e["src"]), Path(e["dst"])
        try:
            if e["op"] == "copy":
                dst.unlink()
            else:
                if src.exists():
                    raise FileExistsError(f"{src} exists again, left {dst} alone")
                src.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(dst), str(src))
            undone += 1
        except Exception as ex:
            errors.append(f"{dst}: {ex}")
    log.replace(log.with_suffix(".undone"))
    # tidy empty folders we created (type subfolder, then destination)
    for d in sorted({Path(e["dst"]).parent for e in entries}, key=lambda p: -len(p.parts)):
        for folder in (d, d.parent):
            try:
                folder.rmdir()
            except OSError:
                pass
    return undone, errors, log


# ─────────────────────────── CLI ───────────────────────────

def run_cli(a):
    if a.undo:
        n, errs, log = undo_last()
        print(f"Undid {n} change(s)" + (f" from {log.name}" if log else ""))
        for e in errs:
            print("  !", e)
        return 1 if errs and not n else 0
    if not a.path:
        print("Give a folder to scan.", file=sys.stderr)
        return 2
    groups = scan(a.path, not a.no_recursive, a.ignore_case, a.hidden,
                  exclude=a.dest if a.mode != "inplace" else None)
    dups = {k: v for k, v in groups.items() if len(v) > 1}
    print(f"{sum(map(len, groups.values()))} files, {len(dups)} name(s) used more than once.")
    plan = build_plan(groups, a.mode, a.dest, a.by_type, a.style, a.order,
                      not a.rename_all, a.ignore_case)
    for src, dst in plan:
        print(f"  {src}\n    -> {dst}")
    if not plan:
        print("Nothing to do.")
        return 0
    if not a.apply:
        print(f"\n{len(plan)} change(s) planned. Add --apply to do it.")
        return 0
    done, errs, log = apply_plan(plan, a.mode)
    print(f"\nDone: {len(done)} change(s). Undo with: samename --undo")
    for e in errs:
        print("  !", e)
    return 1 if errs else 0


# ─────────────────────────── GUI ───────────────────────────

def run_gui():
    try:
        import tkinter as tk
        from tkinter import ttk, filedialog, messagebox
    except ImportError:
        print("Tkinter isn't installed. Install it with one of:\n"
              "  sudo apt install python3-tk      (Debian/Ubuntu/Mint)\n"
              "  sudo dnf install python3-tkinter (Fedora)\n"
              "  sudo pacman -S tk                (Arch)\n"
              "or use the command line: samename --cli --help", file=sys.stderr)
        return 1

    root = tk.Tk()
    root.title(APP_NAME)
    root.geometry("980x660")
    root.minsize(760, 480)
    style = ttk.Style()
    if "clam" in style.theme_names():
        style.theme_use("clam")

    v = {
        "folder": tk.StringVar(value=str(Path.home())),
        "dest": tk.StringVar(value=str(Path.home() / "Sorted")),
        "recursive": tk.BooleanVar(value=True),
        "ignore_case": tk.BooleanVar(value=False),
        "hidden": tk.BooleanVar(value=False),
        "mode": tk.StringVar(value="inplace"),
        "by_type": tk.BooleanVar(value=True),
        "style": tk.StringVar(value=STYLES["number"]),
        "order": tk.StringVar(value=ORDERS["oldest"]),
        "keep_first": tk.BooleanVar(value=True),
        "status": tk.StringVar(value="Pick a folder and press Scan."),
    }
    state = {"plan": [], "mode": "inplace"}

    pad = {"padx": 6, "pady": 4}
    main = ttk.Frame(root, padding=10)
    main.pack(fill="both", expand=True)

    # source
    src = ttk.LabelFrame(main, text="Folder to scan", padding=8)
    src.pack(fill="x")
    ttk.Entry(src, textvariable=v["folder"]).pack(side="left", fill="x", expand=True, **pad)
    ttk.Button(src, text="Browse…", command=lambda: _pick(v["folder"])).pack(side="left", **pad)
    ttk.Checkbutton(src, text="Include subfolders", variable=v["recursive"]).pack(side="left", **pad)
    ttk.Checkbutton(src, text="Ignore case", variable=v["ignore_case"]).pack(side="left", **pad)
    ttk.Checkbutton(src, text="Hidden files", variable=v["hidden"]).pack(side="left", **pad)

    # action
    act = ttk.LabelFrame(main, text="What to do", padding=8)
    act.pack(fill="x", pady=(8, 0))
    row1 = ttk.Frame(act); row1.pack(fill="x")
    for key, label in MODES.items():
        ttk.Radiobutton(row1, text=label, value=key, variable=v["mode"],
                        command=lambda: _sync()).pack(side="left", **pad)
    row2 = ttk.Frame(act); row2.pack(fill="x")
    ttk.Label(row2, text="Destination:").pack(side="left", **pad)
    dest_entry = ttk.Entry(row2, textvariable=v["dest"])
    dest_entry.pack(side="left", fill="x", expand=True, **pad)
    dest_btn = ttk.Button(row2, text="Browse…", command=lambda: _pick(v["dest"]))
    dest_btn.pack(side="left", **pad)
    by_type_cb = ttk.Checkbutton(row2, text="Sort into subfolders by file type", variable=v["by_type"])
    by_type_cb.pack(side="left", **pad)

    row3 = ttk.Frame(act); row3.pack(fill="x")
    ttk.Label(row3, text="New names:").pack(side="left", **pad)
    ttk.Combobox(row3, textvariable=v["style"], values=list(STYLES.values()),
                 state="readonly", width=34).pack(side="left", **pad)
    ttk.Label(row3, text="Number in order:").pack(side="left", **pad)
    ttk.Combobox(row3, textvariable=v["order"], values=list(ORDERS.values()),
                 state="readonly", width=14).pack(side="left", **pad)
    ttk.Checkbutton(row3, text="First file keeps its name", variable=v["keep_first"]).pack(side="left", **pad)

    # buttons
    bar = ttk.Frame(main); bar.pack(fill="x", pady=8)
    scan_btn = ttk.Button(bar, text="Scan & preview", command=lambda: _scan())
    scan_btn.pack(side="left")
    apply_btn = ttk.Button(bar, text="Apply changes", command=lambda: _apply(), state="disabled")
    apply_btn.pack(side="left", padx=6)
    undo_btn = ttk.Button(bar, text="Undo last", command=lambda: _undo())
    undo_btn.pack(side="left")
    ttk.Label(bar, textvariable=v["status"]).pack(side="left", padx=12)

    # preview
    tf = ttk.Frame(main); tf.pack(fill="both", expand=True)
    tree = ttk.Treeview(tf, columns=("new",), show="tree headings")
    tree.heading("#0", text="Current file")
    tree.heading("new", text="Becomes")
    tree.column("#0", width=470)
    tree.column("new", width=470)
    ys = ttk.Scrollbar(tf, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=ys.set)
    tree.pack(side="left", fill="both", expand=True)
    ys.pack(side="right", fill="y")
    tree.tag_configure("group", font=("TkDefaultFont", 10, "bold"))

    def key_of(var, table):
        return next(k for k, lbl in table.items() if lbl == var.get())

    def _pick(var):
        d = filedialog.askdirectory(initialdir=var.get() or str(Path.home()))
        if d:
            var.set(d)

    def _sync():
        s = "disabled" if v["mode"].get() == "inplace" else "normal"
        for w in (dest_entry, dest_btn, by_type_cb):
            w.configure(state=s)
        apply_btn.configure(state="disabled")
        state["plan"] = []

    def _scan():
        folder = Path(v["folder"].get()).expanduser()
        if not folder.is_dir():
            messagebox.showerror(APP_NAME, f"Not a folder:\n{folder}")
            return
        mode = v["mode"].get()
        dest = v["dest"].get().strip() if mode != "inplace" else None
        if mode != "inplace" and not dest:
            messagebox.showerror(APP_NAME, "Choose a destination folder.")
            return
        v["status"].set("Scanning…"); root.update_idletasks()
        try:
            groups = scan(folder, v["recursive"].get(), v["ignore_case"].get(),
                          v["hidden"].get(), exclude=dest)
            plan = build_plan(groups, mode, dest, v["by_type"].get(),
                              key_of(v["style"], STYLES), key_of(v["order"], ORDERS),
                              v["keep_first"].get(), v["ignore_case"].get())
        except Exception as e:
            messagebox.showerror(APP_NAME, str(e))
            v["status"].set("Scan failed.")
            return
        state["plan"], state["mode"] = plan, mode
        tree.delete(*tree.get_children())
        changes = {src: dst for src, dst in plan}
        base = folder.resolve()

        def rel(p):
            try:
                return str(p.relative_to(base))
            except ValueError:
                return str(p)

        dup_groups = {k: f for k, f in groups.items() if len(f) > 1}
        shown = dup_groups if mode == "inplace" else groups
        for k in sorted(shown, key=lambda k: (-len(shown[k]), k)):
            files = shown[k]
            if mode != "inplace" and len(files) == 1 and files[0] not in changes:
                continue
            gid = tree.insert("", "end", text=f"{files[0].name}   ×{len(files)}",
                              open=len(files) > 1, tags=("group",))
            for p in files:
                tree.insert(gid, "end", text=rel(p),
                            values=(str(changes[p]) if p in changes and mode != "inplace"
                                    else changes[p].name if p in changes else "(unchanged)",))
        total = sum(map(len, groups.values()))
        v["status"].set(f"{total} files · {len(dup_groups)} shared names · {len(plan)} change(s) ready")
        apply_btn.configure(state="normal" if plan else "disabled")

    def _apply():
        plan, mode = state["plan"], state["mode"]
        if not plan:
            return
        verb = {"inplace": "Rename", "move": "Move", "copy": "Copy"}[mode]
        if not messagebox.askyesno(APP_NAME, f"{verb} {len(plan)} file(s)?\nYou can undo this afterwards."):
            return
        scan_btn.configure(state="disabled"); apply_btn.configure(state="disabled")

        def prog(n, t):
            if n % 25 == 0 or n == t:
                v["status"].set(f"Working… {n}/{t}"); root.update_idletasks()

        done, errs, _ = apply_plan(plan, mode, prog)
        scan_btn.configure(state="normal")
        state["plan"] = []
        tree.delete(*tree.get_children())
        v["status"].set(f"Done: {len(done)} change(s), {len(errs)} problem(s).")
        if errs:
            messagebox.showwarning(APP_NAME, "Some files were skipped:\n\n" + "\n".join(errs[:20]))

    def _undo():
        log = latest_log()
        if not log:
            messagebox.showinfo(APP_NAME, "Nothing to undo.")
            return
        count = len(json.loads(log.read_text()))
        if not messagebox.askyesno(APP_NAME, f"Undo the last run ({count} change(s))?"):
            return
        n, errs, _ = undo_last()
        tree.delete(*tree.get_children())
        apply_btn.configure(state="disabled")
        v["status"].set(f"Undid {n} change(s).")
        if errs:
            messagebox.showwarning(APP_NAME, "\n".join(errs[:20]))

    _sync()
    root.mainloop()
    return 0


def main():
    ap = argparse.ArgumentParser(prog="samename", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cli", action="store_true", help="run without the window")
    ap.add_argument("path", nargs="?", help="folder to scan")
    ap.add_argument("--mode", choices=MODES, default="inplace")
    ap.add_argument("--dest", help="destination folder for move/copy")
    ap.add_argument("--by-type", action="store_true", help="put files in subfolders by extension")
    ap.add_argument("--style", choices=STYLES, default="number")
    ap.add_argument("--order", choices=ORDERS, default="oldest")
    ap.add_argument("--rename-all", action="store_true", help="also rename the first file of each group")
    ap.add_argument("--no-recursive", action="store_true")
    ap.add_argument("--ignore-case", action="store_true")
    ap.add_argument("--hidden", action="store_true")
    ap.add_argument("--apply", action="store_true", help="actually make the changes")
    ap.add_argument("--undo", action="store_true", help="reverse the last applied run")
    a = ap.parse_args()
    if a.cli or a.undo or a.apply:
        return run_cli(a)
    return run_gui()


if __name__ == "__main__":
    sys.exit(main())
