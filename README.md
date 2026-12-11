# ai-serve-folders

Folders on your computer as tools for [ai-serve](https://github.com/geonom/ai-serve)'s agents -- the assistant
([ai-serve-assistant](https://github.com/geonom/ai-serve-assistant)) and anything else using ai-serve's tool hub. You
open the folders; agents can then list, find and read what is in them, and hand on pictures and PDFs. AGPL-3.0, alpha.

Read only: agents change, move or delete nothing.

## Install

In the ai-serve dashboard: *Apps & Services → Plugins → Folders → Install*, then *Run setup*. Or in your ai-serve
folder:

```bash
./ai-serve plugin add https://github.com/geonom/ai-serve-folders
```

Setup needs `uv` (or Python 3.10 or newer) and installs FastAPI into `.venv` in this folder.

## Use

1. Start it under *Apps & Services* and click *Open*: a page at `http://127.0.0.1:8102` where you open folders by
   their full path (e.g. `/home/you/Documents`) and close them again. The list is kept in `folders.json` here.
2. In ai-serve, switch the tools on under *Access & API → Tools for agents*. They are `read` tools.

| Tool | What it does |
|---|---|
| `folder_list` | without arguments: the open folders; with a folder (and a path in it): its subfolders and files |
| `folder_find` | files by name (all words, or a pattern like `*.pdf`) and/or by words a text file contains |
| `folder_read` | the text of a text file (notes, Markdown, CSV, code), in parts for long files |
| `folder_take` | hands on a picture (JPEG, PNG, GIF, WebP) or PDF, up to 20 MB -- the assistant keeps it in the project, where it can be looked at or read |

Office documents and other formats can't be read yet.

## What agents can't reach

- System folders, your whole home folder, a folder above it, and hidden folders can't be opened.
- Hidden files and folders (`.env`, `.git`, `.ssh` ...) are never listed or read.
- A path an agent names must stay inside an open folder: no `..`, no absolute paths, and a link inside the folder that
  points elsewhere is refused (it is judged by where it leads).
- The page that opens folders answers only at this computer, and refuses requests coming from other web pages.

What agents read goes into a language model's context. With ai-serve's own models it stays on this computer; an agent
using an outside service sends it there.

## State

Tested: the rules for folders and paths, listing, finding, reading and handing on, the page and its guard, and the
answers against ai-serve's own checks (`pytest`, also in CI on Linux and macOS). Live on Linux with the assistant
(Gemma 4 12B), 2026-12-11: asked for a meter reading "in my notes", it listed the open folder, read the right note
and answered with the figure and the file; asked to describe a picture from the folder, it handed it on and described
it correctly. Not yet tried on a Mac.
