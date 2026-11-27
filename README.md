# Same Name Sorter

Type some characters and it finds every file and folder (including inside subfolders) whose name contains them. Then it replaces those characters with something else, or removes them and keeps the rest of the name.

```
Find: " copy"   Replace with: (empty)

photo copy.jpg     -> photo.jpg
Vacation copy/     -> Vacation/
```

Matching ignores upper/lower case. If a new name is already taken, it adds (1), (2)… so nothing is ever overwritten.

## Install (Ubuntu)

```sh
sudo apt install -y git python3-tk
git clone https://github.com/cushchris19/same-name-sorter.git
cd same-name-sorter && sh install.sh
```

## Use

1. Open **Same Name Sorter** from the app menu.
2. **Folder:** pick where to look (click **Choose…**).
3. **Find:** type the characters, then press **Enter** or **Search**.
4. **Replace with:** type the new text, or leave it empty to just remove the characters.
5. Check the list, then click **Rename**.

From the terminal instead:

```sh
samename ~/Pictures " copy"          # remove " copy" from names
samename ~/Pictures IMG Holiday      # replace "IMG" with "Holiday"
```

## Update

```sh
cd ~/same-name-sorter && git pull && sh install.sh
```
