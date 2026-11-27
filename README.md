# Same Name Sorter

A small Linux app that finds files sharing the same name and gives each one a unique name — in place, or while moving/copying them all into one folder (optionally sorted into subfolders by file type). Shows a preview first and can undo the last run.

## Install (Ubuntu / Debian)

```sh
sudo apt install -y git python3 python3-tk
git clone https://github.com/cushchris19/same-name-sorter.git
cd same-name-sorter
sh install.sh
```

Then open **Same Name Sorter** from your app menu, or run `samename`.
If `samename` isn't found, log out and back in (or run `source ~/.profile`) so `~/.local/bin` is on your PATH.

## What it can do

- **Rename in place** — every file stays where it is, clashing names get made unique.
- **Move / copy into a folder** — gather everything into one folder, optionally into `jpg/`, `pdf/`, `txt/`… subfolders.
- **Naming styles** — number `photo (1).jpg`, source folder `photo - Vacation.jpg`, or modified date `photo 2024-05-01 10.22.13.jpg`.
- **Numbering order** — oldest, newest, largest, or path A→Z; optionally the first file keeps its original name.
- Never overwrites a file. **Undo last** reverses the most recent run.

## Command line

Without `--apply` it only prints a preview.

```sh
samename --cli ~/Pictures
samename --cli ~/Downloads --mode move --dest ~/Sorted --by-type --apply
samename --undo
samename --cli --help
```

## Update / uninstall

```sh
cd same-name-sorter && git pull && sh install.sh          # update
rm ~/.local/bin/samename ~/.local/share/applications/samename.desktop   # uninstall
```
