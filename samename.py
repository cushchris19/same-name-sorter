#!/usr/bin/env python3
"""
Same Name Sorter: type some characters, find every file and folder whose name
contains them, then replace those characters with something else, or remove
them and keep the rest of the name.

  samename                            open the window
  samename FOLDER TEXT [REPLACEMENT]  do it in the terminal
                                      (no REPLACEMENT = remove TEXT)
"""
import os
import re
import sys
from pathlib import Path


def find_matches(folder, text):
    """Every file and folder under `folder` whose name contains `text` (any case)."""
    if not text:
        return []
    pattern = re.compile(re.escape(text), re.IGNORECASE)
    matches = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in dirnames + sorted(filenames):
            if not name.startswith(".") and pattern.search(name):
                matches.append(Path(dirpath) / name)
    return matches


def plan_renames(matches, text, replacement):
    """Return [(path, new_name or None, note)] for each match."""
    pattern = re.compile(re.escape(text), re.IGNORECASE)
    taken = {}  # folder -> names already there or already planned
    plan = []
    for p in matches:
        new = re.sub(r"\s{2,}", " ", pattern.sub(lambda m: replacement, p.name)).strip()
        if p.is_file():  # tidy "photo .jpg" -> "photo.jpg"
            stem, ext = os.path.splitext(new)
            new = stem.strip() + ext if stem.strip() else new
        if not new or new.startswith("."):
            plan.append((p, None, "skipped: name would be empty"))
            continue
        if new == p.name:
            plan.append((p, None, "no change"))
            continue
        used = taken.setdefault(p.parent, {x.name for x in p.parent.iterdir()})
        if new in used:
            stem, ext = os.path.splitext(new) if p.is_file() else (new, "")
            n = 1
            while f"{stem} ({n}){ext}" in used:
                n += 1
            new = f"{stem} ({n}){ext}"
        used.add(new)
        plan.append((p, new, ""))
    return plan


def do_renames(plan):
    """Rename deepest items first so folder paths stay valid. Returns (count, errors)."""
    count, errors = 0, []
    for p, new, _ in sorted(plan, key=lambda r: -len(r[0].parts)):
        if not new:
            continue
        target = p.with_name(new)
        try:
            if target.exists():
                raise FileExistsError(f"{new} already exists")
            p.rename(target)
            count += 1
        except OSError as e:
            errors.append(f"{p}: {e}")
    return count, errors


# ─────────────── terminal ───────────────

def run_terminal(folder, text, replacement):
    folder = Path(folder).expanduser()
    if not folder.is_dir():
        print(f"Not a folder: {folder}")
        return 1
    plan = plan_renames(find_matches(folder, text), text, replacement)
    if not plan:
        print(f'Nothing found containing "{text}".')
        return 0
    for p, new, note in plan:
        print(f"{p.relative_to(folder)}  ->  {new or note}")
    todo = sum(1 for _, new, _ in plan if new)
    if not todo or input(f"\nRename {todo} item(s)? [y/N] ").strip().lower() != "y":
        return 0
    count, errors = do_renames(plan)
    print(f"Renamed {count} item(s).")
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
              "Or use the terminal:      samename FOLDER TEXT [REPLACEMENT]")
        return 1

    root = tk.Tk()
    root.title("Same Name Sorter")
    root.geometry("900x560")
    folder = tk.StringVar(value=str(Path.home()))
    find = tk.StringVar()
    replace = tk.StringVar()
    status = tk.StringVar(value="Type some characters and press Search.")
    state = {"matches": [], "plan": []}

    form = ttk.Frame(root, padding=10)
    form.pack(fill="x")
    form.columnconfigure(1, weight=1)

    ttk.Label(form, text="Folder:").grid(row=0, column=0, sticky="w", pady=3)
    ttk.Entry(form, textvariable=folder).grid(row=0, column=1, sticky="ew", padx=6)
    ttk.Button(form, text="Choose…", command=lambda: choose()).grid(row=0, column=2, sticky="ew")

    ttk.Label(form, text="Find:").grid(row=1, column=0, sticky="w", pady=3)
    find_entry = ttk.Entry(form, textvariable=find)
    find_entry.grid(row=1, column=1, sticky="ew", padx=6)
    ttk.Button(form, text="Search", command=lambda: search()).grid(row=1, column=2, sticky="ew")

    ttk.Label(form, text="Replace with:").grid(row=2, column=0, sticky="w", pady=3)
    ttk.Entry(form, textvariable=replace).grid(row=2, column=1, sticky="ew", padx=6)
    rename_btn = ttk.Button(form, text="Rename", state="disabled", command=lambda: rename())
    rename_btn.grid(row=2, column=2, sticky="ew")
    ttk.Label(form, text="Leave empty to remove the characters and keep the rest of the name.",
              foreground="gray").grid(row=3, column=1, sticky="w", padx=6)

    ttk.Label(root, textvariable=status, padding=(10, 0)).pack(fill="x")

    frame = ttk.Frame(root, padding=10)
    frame.pack(fill="both", expand=True)
    tree = ttk.Treeview(frame, columns=("name", "new", "where"), show="headings")
    tree.heading("name", text="Current name")
    tree.heading("new", text="New name")
    tree.heading("where", text="In folder")
    tree.column("name", width=260)
    tree.column("new", width=260)
    tree.column("where", width=320)
    bar = ttk.Scrollbar(frame, command=tree.yview)
    tree.configure(yscrollcommand=bar.set)
    tree.pack(side="left", fill="both", expand=True)
    bar.pack(side="right", fill="y")

    def choose():
        d = filedialog.askdirectory(initialdir=folder.get() or str(Path.home()))
        if d:
            folder.set(d)
            if find.get():
                search()

    def refresh_preview(*_):
        tree.delete(*tree.get_children())
        if not state["matches"]:
            rename_btn.configure(state="disabled")
            return
        state["plan"] = plan_renames(state["matches"], find.get(), replace.get())
        base = Path(folder.get()).expanduser()
        for p, new, note in state["plan"]:
            slash = "/" if p.is_dir() else ""
            where = str(p.parent.relative_to(base)) if p.parent != base else "."
            tree.insert("", "end", values=(p.name + slash, (new + slash) if new else note, where))
        todo = sum(1 for _, new, _ in state["plan"] if new)
        status.set(f"Found {len(state['matches'])} item(s). {todo} will be renamed.")
        rename_btn.configure(state="normal" if todo else "disabled")

    def search(*_):
        base = Path(folder.get()).expanduser()
        if not base.is_dir():
            messagebox.showerror("Same Name Sorter", f"Not a folder:\n{base}")
            return
        if not find.get():
            status.set("Type some characters to find.")
            return
        status.set("Searching…")
        root.update_idletasks()
        state["matches"] = find_matches(base, find.get())
        if not state["matches"]:
            tree.delete(*tree.get_children())
            rename_btn.configure(state="disabled")
            status.set(f'Nothing found containing "{find.get()}".')
            return
        refresh_preview()

    def rename():
        count, errors = do_renames(state["plan"])
        state["matches"] = []
        tree.delete(*tree.get_children())
        rename_btn.configure(state="disabled")
        status.set(f"Renamed {count} item(s)." + (f" {len(errors)} could not be renamed." if errors else ""))
        if errors:
            messagebox.showwarning("Same Name Sorter", "\n".join(errors[:20]))

    find.trace_add("write", lambda *_: (state.update(matches=[]), refresh_preview(),
                                        status.set("Press Search.")))
    replace.trace_add("write", refresh_preview)
    find_entry.bind("<Return>", search)
    find_entry.focus()
    root.mainloop()
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    if args:
        if len(args) < 2:
            print("Usage: samename FOLDER TEXT [REPLACEMENT]")
            sys.exit(2)
        sys.exit(run_terminal(args[0], args[1], args[2] if len(args) > 2 else ""))
    sys.exit(run_window())
