# Tide Sort

<img width="902" height="739" alt="thumb" src="https://github.com/user-attachments/assets/54419c7d-7619-406f-a0b5-091c4f7cca6c" />
<img width="892" height="727" alt="Screenshot 2027-01-01 075456" src="https://github.com/user-attachments/assets/51ad0e4a-1218-4738-961e-b029039a5c01" />
<img width="895" height="743" alt="Screenshot 2027-01-01 075519" src="https://github.com/user-attachments/assets/664ce31e-b713-45c6-8f09-b1aeea9950e0" />
<img width="895" height="735" alt="Screenshot 2027-01-01 075606" src="https://github.com/user-attachments/assets/0f037d8c-a1b6-499a-83d3-80637c766a9e" />

**Tide Sort** is a local, rule-based desktop file organizer by Kitchen Table Tech (available on the Microsoft Store) that sorts the files in any chosen folder strictly by **file extension**.

Pick a folder, run the sort, and Tide Sort moves top-level files into clean category folders—no AI, no guesswork, and no cloud uploads.

## Features

- **Rule-Based Extension Sorting**: Organizes files deterministically into predefined category folders, creates uppercase extension folders for unrecognized extensions (e.g., `.log` → `LOG`), and places files with no extension into `Uncategorized`.
- **Safe Duplicate Handling**: Never overwrites existing files. If a filename already exists in the destination folder, it appends a numbered suffix (`file_1.ext`, `file_2.ext`, etc.).
- **Non-Recursive by Design**: Leaves existing subfolders untouched so nested project directories stay intact.
- **Built-In Preview & Summary**: Generates a preview mapping before moving files and displays a summary after sorting.
- **Searchable History & Lifetime Stats**: Logs every session, individual file move, and error in a local SQLite database with summary and detail views, search filtering, and lifetime statistics.
- **Custom OpenGL Desktop UI**: Built with Python, GLFW, and PyOpenGL with custom text rendering and an async file logger.
- **Privacy First**: Runs entirely offline on your machine.

## How Files Are Categorized

| Folder | Extensions |
| --- | --- |
| `Images` | `.jpg`, `.jpeg`, `.png`, `.gif`, `.heic`, `.bmp`, `.svg`, `.webp` |
| `PDF` | `.pdf` |
| `WordProcessing` | `.docx`, `.doc`, `.odt`, `.pages` |
| `Presentations` | `.pptx`, `.ppt`, `.odp`, `.key` |
| `Spreadsheets` | `.xlsx`, `.xls`, `.csv`, `.ods`, `.numbers` |
| `Text` | `.txt`, `.md`, `.rtf` |
| `Archives` | `.zip`, `.rar`, `.7z`, `.tar.gz`, `.tar`, `.gz` |
| `Code` | `.py`, `.js`, `.css`, `.java`, `.json`, `.xml`, `.cpp`, `.c`, `.h` |
| `Web Pages` | `.html`, `.htm` |
| `Videos` | `.mp4`, `.avi`, `.mov`, `.mkv`, `.flv`, `.wmv`, `.webm` |
| `Audio` | `.mp3`, `.wav`, `.flac`, `.aac`, `.ogg`, `.m4a` |
| `Install` | `.exe`, `.vsix`, `.msi`, `.whl`, `.cat`, `.inf`, `.sys`, `.dat`, `.dmg`, `.pkg` |
| `Calendar` | `.ics` |
| `Executable` | `.ps1`, `.bat`, `.sh`, `.cmd` |
| `Fonts` | `.ttf`, `.otf`, `.woff`, `.woff2` |
| `<EXT>` | Any other extension (uppercased without the leading dot) |
| `Uncategorized` | Files without an extension |

## Local Data Storage

Organization history is stored locally in a SQLite database (`history.db`):

- **Windows**: `%LOCALAPPDATA%\Tide Sort\history.db`
- **macOS**: `~/Library/Application Support/Tide Sort/history.db`
- **Linux**: `~/.local/share/Tide Sort/history.db`

The database tracks `organization_sessions`, `file_moves`, and errors, and automatically trims older records past the configured cap (`MAX = 10000`).

## Tech Stack

- **Language**: Python
- **UI & Rendering**: `glfw`, `PyOpenGL`, `pyglm`, `Pillow`, `numpy`
- **Dialogs & Storage**: `tkinter` (folder picker), `sqlite3` (history database)
- **Packaging**: PyInstaller (`Tide Sort.spec`) / MSIX for Microsoft Store distribution

## Running from Source

1. Install the required dependencies in your Python environment:

   ```bash
   pip install -r requirements.txt
   ```

2. Launch the application:

   ```bash
   python app.py
   ```

> **Note**: Make sure the required `Assets/` directory, `view_manager.py`, and `view_constants.py` modules are available in your local checkout if running directly from source.

## Packaging (Windows)

Build the standalone executable with PyInstaller using the included spec file:

```bash
pyinstaller "Tide Sort.spec"
```

Note that `Tide Sort.spec` references local GLFW DLL paths (`glfw3.dll`, `msvcr120.dll`) and `Assets\folder_cleaner_icon_3.png`; update those paths if building on a different machine or environment.

## Project Structure

| File | Purpose |
| --- | --- |
| `app.py` | Application entry point, main loop, and event routing |
| `clean_dir.py` | Core extension-based sorting, path validation, preview, and duplicate handling |
| `organizer.py` | Folder selection screen and sort execution |
| `preview.py` | Preview/summary view for planned and completed moves |
| `history.py` | SQLite history database and searchable History UI |
| `menu.py` | Navigation sidebar and support email action |
| `gui.py` | Window initialization and OpenGL frame setup |
| `gl_wrapper.py` / `glfw_wrapper.py` | OpenGL and GLFW wrappers |
| `render_text.py` / `text_cutout_effect.py` | Text rendering and cutout button effects |
| `background.py` / `icon.py` | Shared background and window icon loaders |
| `helpers.py` | Shared drawing, layout, and resource-path utilities |
| `eula.py` | End User License Agreement screen |
| `async_logger.py` | Asynchronous file logger |
| `generate_text_assets.py` | Helper script for generating pre-rendered UI text assets |
| `organize_by_subject.py` | Standalone experimental script (not wired into the app) |
| `Tide Sort.spec` | PyInstaller build configuration |
| `documentation.txt` | Third-party license notices (NumPy, Pillow, GLFW, PyOpenGL, Python) |

## Third-Party Licenses

See [`documentation.txt`](documentation.txt) for bundled third-party license notices (NumPy, Pillow, GLFW, PyOpenGL, and Python).

## Support

Use the **Contact** button in the app sidebar or email [raydebra89@gmail.com](mailto:raydebra89@gmail.com).
