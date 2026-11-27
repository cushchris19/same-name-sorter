# Same Name Sorter

Finds files with the same name in a folder (and its subfolders), lists them sorted by name, and renames them so each one is unique:

```
a/photo.jpg   keeps its name
b/photo.jpg   -> photo (1).jpg
c/photo.jpg   -> photo (2).jpg
```

## Install (Ubuntu)

```sh
sudo apt install -y git python3-tk
git clone https://github.com/cushchris19/same-name-sorter.git
cd same-name-sorter && sh install.sh
```

## Use

1. Open **Same Name Sorter** from the app menu (or run `samename`).
2. Click **Choose folder…**. The files with the same name are listed with their new names.
3. Click **Rename**.

From the terminal instead: `samename ~/some-folder`. It shows the list, then asks before renaming.

## Update

```sh
cd ~/same-name-sorter && git pull && sh install.sh
```
