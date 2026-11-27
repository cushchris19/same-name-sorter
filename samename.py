#!/usr/bin/env python3
"""
Same Name Sorter: finds files with the same name inside a folder (and its
subfolders), lists them sorted by name, and renames them so every name is
unique: photo.jpg, photo (1).jpg, photo (2).jpg ...

  samename            open the window
  samename FOLDER     do it in the terminal
"""
import os
import sys
from collections import defaultdict
from pathlib import Path


def all_files(folder):
    """{name: [paths]} for every file under folder (hidden ones skipped)."""
    groups = defaultdict(list)
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for f in filenames:
            p = Path(dirpath) / f
            if not f.startswith(".") and p.is_file() and not p.is_symlink():
                groups[f].append(p)
    return groups


def find_same_names(folder):
    """Return {name: [paths]} for names used by more than one file, sorted."""
    groups = all_files(folder)
    return {name: sorted(paths) for name, paths in sorted(groups.items(), key=lambda g: g[0].lower())
            if len(paths) > 1}


def plan_renames(folder, groups):
    """First file of each name keeps it; the rest get (1), (2)... Returns [(old, new)].
    New names are unique across the whole folder, so no new clashes are made."""
    used = set(all_files(folder))
    renames = []
    for name, paths in groups.items():
        stem, ext = os.path.splitext(name)
        n = 0
        for p in paths[1:]:
            while True:
                n += 1
                new = p.with_name(f"{stem} ({n}){ext}")
                if new.name not in used and not new.exists():
                    break
            used.add(new.name)
            renames.append((p, new))
    return renames


def do_renames(renames):
    errors = []
    for old, new in renames:
        try:
            if new.exists():
                raise FileExistsError(f"{new.name} already exists")
            old.rename(new)
        except OSError as e:
            errors.append(f"{old}: {e}")
    return errors


# ─────────────── terminal ───────────────

def run_terminal(folder):
    folder = Path(folder).expanduser()
    if not folder.is_dir():
        print(f"Not a folder: {folder}")
        return 1
    renames = plan_renames(folder, find_same_names(folder))
    if not renames:
        print("No files with the same name.")
        return 0
    for old, new in renames:
        print(f"{old.relative_to(folder)}  ->  {new.name}")
    if input(f"\nRename {len(renames)} file(s)? [y/N] ").strip().lower() != "y":
        return 0
    errors = do_renames(renames)
    print(f"Renamed {len(renames) - len(errors)} file(s).")
    for e in errors:
        print("  could not rename", e)
    return 0


# ─────────────── window ───────────────

def run_window():
    try:
        import tkinter as tk
        from tkinter import ttk, filedialog, messagebox
    except ImportError:
        print("The window needs Tkinter:  sudo apt install python3-tk\n"
              "Or use the terminal:      samename FOLDER")
        return 1

    root = tk.Tk()
    root.title("Same Name Sorter")
    root.geometry("800x520")
    state = {"folder": None, "renames": []}

    top = ttk.Frame(root, padding=10)
    top.pack(fill="x")
    ttk.Button(top, text="Choose folder…", command=lambda: choose()).pack(side="left")
    rename_btn = ttk.Button(top, text="Rename", state="disabled", command=lambda: rename())
    rename_btn.pack(side="left", padx=8)
    status = tk.StringVar(value="Choose a folder to find files with the same name.")
    ttk.Label(top, textvariable=status).pack(side="left", padx=8)

    frame = ttk.Frame(root, padding=(10, 0, 10, 10))
    frame.pack(fill="both", expand=True)
    tree = ttk.Treeview(frame, columns=("new",), show="tree headings")
    tree.heading("#0", text="File")
    tree.heading("new", text="New name")
    tree.column("#0", width=500)
    tree.column("new", width=260)
    bar = ttk.Scrollbar(frame, command=tree.yview)
    tree.configure(yscrollcommand=bar.set)
    tree.pack(side="left", fill="both", expand=True)
    bar.pack(side="right", fill="y")

    def show():
        folder = state["folder"]
        tree.delete(*tree.get_children())
        groups = find_same_names(folder)
        state["renames"] = plan_renames(folder, groups)
        new_names = dict(state["renames"])
        for name, paths in groups.items():
            g = tree.insert("", "end", text=f"{name}  ({len(paths)} files)", open=True)
            for p in paths:
                tree.insert(g, "end", text=str(p.relative_to(folder)),
                            values=(new_names[p].name if p in new_names else "keeps its name",))
        n = len(state["renames"])
        status.set(f"{n} file(s) will be renamed." if n else "No files with the same name.")
        rename_btn.configure(state="normal" if n else "disabled")

    def choose():
        d = filedialog.askdirectory(initialdir=str(Path.home()))
        if d:
            state["folder"] = Path(d)
            show()

    def rename():
        errors = do_renames(state["renames"])
        show()
        status.set("Done. Every file now has its own name." if not errors else
                   f"Done, but {len(errors)} file(s) could not be renamed.")
        if errors:
            messagebox.showwarning("Same Name Sorter", "\n".join(errors[:20]))

    root.mainloop()
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    sys.exit(run_terminal(sys.argv[1]) if len(sys.argv) > 1 else run_window())
