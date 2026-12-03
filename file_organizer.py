import json
import logging
import shutil
import sys
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

#which file types go into which folder
folders = {
    "Documents": [".pdf", ".txt", ".doc", ".docx", ".xls", ".xlsx", ".csv",
                  ".ppt", ".pptx", ".odt", ".rtf", ".md"],
    "Images": [".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg",
               ".heic", ".tiff"],
    "Videos": [".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm"],
    "Music": [".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"],
    "Archives": [".zip", ".rar", ".7z", ".tar", ".gz"],
    "Code": [".py", ".js", ".ts", ".html", ".css", ".json", ".java", ".c",
             ".cpp", ".ipynb"],
    "Installers": [".exe", ".msi", ".dmg", ".pkg", ".deb"],
}
otherFolder = "Others"

#flip the dictionary so we can look up a folder from a file type
extensionToFolder = {}
for folderName in folders:
    for extension in folders[folderName]:
        extensionToFolder[extension] = folderName

#where the app saves its log and undo history
homeFolder = Path.home()
appFolder = homeFolder / ".smart_file_organizer"
logFile = appFolder / "organizer.log"
historyFile = appFolder / "last_run.json"

#folders the app refuses to organise
protectedFolders = [
    homeFolder.resolve(),
    Path(homeFolder.anchor).resolve(),
    Path(sys.prefix).resolve(),
]

#this file's own path, so the app never moves itself
try:
    thisFile = Path(__file__).resolve()
except NameError:
    thisFile = None


#logging function
def setupLogging():
    appFolder.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("smart_file_organizer")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        handler = logging.FileHandler(logFile, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
        logger.addHandler(handler)
    return logger


logger = setupLogging()


#start folder function
def getStartFolder():
    for folder in (homeFolder / "Desktop", homeFolder / "OneDrive" / "Desktop"):
        if folder.is_dir():
            return folder
    return homeFolder


#works out which folder a file belongs in
def getFolderName(file):
    return extensionToFolder.get(file.suffix.lower(), otherFolder)


#adds _1, _2... to the name so no file gets overwritten
def getFreePath(destFolder, file, usedPaths):
    newPath = destFolder / file.name
    number = 1
    while newPath.exists() or newPath in usedPaths:
        newPath = destFolder / f"{file.stem}_{number}{file.suffix}"
        number += 1
    return newPath


#plan function (decides where every file goes, doesn't move anything)
def planMoves(folder):
    plan = []
    usedPaths = []
    for file in sorted(folder.iterdir(), key=lambda f: f.name.lower()):
        if not file.is_file() or file.is_symlink():
            continue
        if file.name.startswith(".") or file.name.lower() == "desktop.ini":
            continue
        if file.resolve() == thisFile:
            continue

        folderName = getFolderName(file)
        newPath = getFreePath(folder / folderName, file, usedPaths)
        usedPaths.append(newPath)
        plan.append({"source": file, "folderName": folderName, "destination": newPath})
    return plan


#move function (moves one file, returns an error message or None)
def moveFile(move):
    try:
        move["destination"].parent.mkdir(exist_ok=True)
        shutil.move(str(move["source"]), str(move["destination"]))
        logger.info("MOVED %s -> %s", move["source"], move["destination"])
        return None
    except PermissionError:
        error = "permission denied (file may be open in another program)"
    except FileNotFoundError:
        error = "file disappeared before it could be moved"
    except OSError as e:
        error = str(e)
    logger.error("FAILED %s: %s", move["source"], error)
    return error


#history functions (save and load the last run so it can be undone)
def saveHistory(folder, moves):
    data = {
        "folder": str(folder),
        "time": datetime.now().isoformat(timespec="seconds"),
        "moves": moves,
    }
    historyFile.write_text(json.dumps(data, indent=2), encoding="utf-8")


def loadHistory():
    try:
        return json.loads(historyFile.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


#undo function (puts the files back where they were)
def undoLastRun():
    history = loadHistory()
    if not history:
        return 0, []

    restored = 0
    errors = []
    for move in reversed(history["moves"]):
        movedFile = Path(move["to"])
        originalPath = Path(move["from"])
        try:
            if originalPath.exists():
                raise FileExistsError(f"{originalPath.name} already exists in the original folder")
            shutil.move(str(movedFile), str(originalPath))
            restored += 1
            logger.info("UNDO %s -> %s", movedFile, originalPath)
            try:
#remove the category folder if it's now empty
                movedFile.parent.rmdir()
            except OSError:
                pass
        except OSError as e:
            errors.append((movedFile.name, str(e)))
            logger.error("UNDO FAILED %s: %s", movedFile, e)

    historyFile.unlink(missing_ok=True)
    return restored, errors


#the window
class FileOrganizerApp:
    def __init__(self, root):
        self.root = root
        root.title("Smart File Organizer")
        root.geometry("820x600")

        self.buildWindow()
        self.updateUndoButton()
        self.folderText.set(str(getStartFolder()))
        self.statusText.set(f"Logs saved to {logFile}")

#builds everything you see on screen
    def buildWindow(self):
        main = ttk.Frame(self.root, padding=16)
        main.pack(fill="both", expand=True)

        ttk.Label(main, text="Smart File Organizer", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(main, text="Sort a folder's files into Documents, Images, Videos and more.").pack(anchor="w", pady=(0, 12))

#folder picker
        folderRow = ttk.Frame(main)
        folderRow.pack(fill="x")
        self.folderText = tk.StringVar()
        ttk.Entry(folderRow, textvariable=self.folderText).pack(side="left", fill="x", expand=True)
        ttk.Button(folderRow, text="Browse...", command=self.browseButton).pack(side="left", padx=(8, 0))

#quick buttons for Desktop and Downloads
        quickFolders = [("Desktop", getStartFolder()), ("Downloads", homeFolder / "Downloads")]
        for name, path in quickFolders:
            if path.is_dir():
                ttk.Button(folderRow, text=name,
                           command=lambda p=path: self.folderText.set(str(p))).pack(side="left", padx=(6, 0))

#preview checkbox, run button and undo button
        buttonRow = ttk.Frame(main)
        buttonRow.pack(fill="x", pady=12)
        self.previewOn = tk.BooleanVar(value=True)
        ttk.Checkbutton(buttonRow, text="Preview mode (safe - nothing is moved)",
                        variable=self.previewOn, command=self.updateRunButton).pack(side="left")
        self.undoButton = ttk.Button(buttonRow, text="Undo last run", command=self.undoButtonClick)
        self.undoButton.pack(side="right")
        self.runButton = ttk.Button(buttonRow, command=self.runButtonClick)
        self.runButton.pack(side="right", padx=(0, 8))
        self.updateRunButton()

#table of files
        tableFrame = ttk.Frame(main)
        tableFrame.pack(fill="both", expand=True)
        columns = ("file", "folder", "moves to", "status")
        self.table = ttk.Treeview(tableFrame, columns=columns, show="headings")
        for column in columns:
            self.table.heading(column, text=column.title())
            self.table.column(column, width=180)
        scrollbar = ttk.Scrollbar(tableFrame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.table.tag_configure("good", foreground="green")
        self.table.tag_configure("bad", foreground="red")

#summary, progress bar and status line
        self.summaryText = tk.StringVar(value="Pick a folder and press the button to see a report.")
        ttk.Label(main, textvariable=self.summaryText, wraplength=760).pack(anchor="w", pady=(10, 4))
        self.progressBar = ttk.Progressbar(main, mode="determinate")
        self.progressBar.pack(fill="x")
        self.statusText = tk.StringVar()
        ttk.Label(main, textvariable=self.statusText).pack(anchor="w", pady=(6, 0))

#changes the button text depending on preview mode
    def updateRunButton(self):
        if self.previewOn.get():
            self.runButton.configure(text="Preview")
        else:
            self.runButton.configure(text="Organize now")

#undo button only works if there is a run to undo
    def updateUndoButton(self):
        if loadHistory():
            self.undoButton.state(["!disabled"])
        else:
            self.undoButton.state(["disabled"])

#browse button function
    def browseButton(self):
        chosen = filedialog.askdirectory(initialdir=self.folderText.get(), title="Choose a folder")
        if chosen:
            self.folderText.set(chosen)

#checks the chosen folder is okay to use
    def getFolder(self):
        text = self.folderText.get().strip()
        if text == "":
            messagebox.showerror("No folder", "Please choose a folder first.")
            return None

        folder = Path(text).expanduser()
        if not folder.is_dir():
            messagebox.showerror("Invalid folder", f"This is not a folder:\n{folder}")
            return None

        if folder.resolve() in protectedFolders:
            messagebox.showwarning(
                "Protected folder",
                "For safety, the app won't organise your home folder, the drive root, "
                "or Python's folder. Pick a subfolder like Desktop or Downloads.")
            return None
        return folder

#run button function (does both the preview and the real move)
    def runButtonClick(self):
        folder = self.getFolder()
        if folder is None:
            return
        preview = self.previewOn.get()

        try:
            plan = planMoves(folder)
        except OSError as e:
            messagebox.showerror("Error", f"Couldn't read the folder:\n{e}")
            return

        self.table.delete(*self.table.get_children())
        if len(plan) == 0:
            self.summaryText.set("Nothing to sort - this folder has no loose files.")
            return

        if not preview:
            question = f"Move {len(plan)} file(s) in\n{folder}\ninto folders?"
            if not messagebox.askyesno("Move files?", question):
                return

#add every file to the table, and count how many go in each folder
        rows = []
        counts = {}
        for move in plan:
            shortPath = move["destination"].relative_to(folder)
            status = "would move" if preview else "waiting"
            row = self.table.insert("", "end", values=(move["source"].name, move["folderName"], shortPath, status))
            rows.append(row)
            counts[move["folderName"]] = counts.get(move["folderName"], 0) + 1
        breakdown = ", ".join(f"{name}: {number}" for name, number in sorted(counts.items()))

        if preview:
            logger.info("PREVIEW %s (%d files)", folder, len(plan))
            self.summaryText.set(f"Preview of {len(plan)} file(s) -> {breakdown}. "
                                 "Untick preview mode and run again to move them.")
            self.statusText.set("Preview only - no files were changed.")
            return

#move the files one by one
        self.runButton.state(["disabled"])
        self.progressBar.configure(maximum=len(plan), value=0)
        logger.info("RUN START %s", folder)
        doneMoves = []
        failedCount = 0

        for number, move in enumerate(plan):
            error = moveFile(move)
            name = move["source"].name
            shortPath = move["destination"].relative_to(folder)
            if error is None:
                doneMoves.append({"from": str(move["source"]), "to": str(move["destination"])})
                self.table.item(rows[number], values=(name, move["folderName"], shortPath, "moved"), tags=("good",))
            else:
                failedCount += 1
                self.table.item(rows[number], values=(name, move["folderName"], error, "failed"), tags=("bad",))
            self.progressBar.step(1)
            self.root.update_idletasks()

        self.runButton.state(["!disabled"])
        logger.info("RUN END moved=%d failed=%d", len(doneMoves), failedCount)

        if doneMoves:
            saveHistory(folder, doneMoves)
        self.updateUndoButton()

        summary = f"Moved {len(doneMoves)} of {len(plan)} file(s) -> {breakdown}."
        if failedCount > 0:
            summary += f" {failedCount} failed (see table)."
        self.summaryText.set(summary)
        self.statusText.set(f"Done. Full log: {logFile}")

        if failedCount > 0:
            messagebox.showwarning("Finished with errors", f"{failedCount} file(s) couldn't be moved.")
        else:
            messagebox.showinfo("Done", f"Organised {len(doneMoves)} file(s).")

#undo button function
    def undoButtonClick(self):
        history = loadHistory()
        if history is None:
            return
        question = f"Put back {len(history['moves'])} file(s) moved on {history['time']}?"
        if not messagebox.askyesno("Undo", question):
            return

        restored, errors = undoLastRun()
        self.table.delete(*self.table.get_children())
        summary = f"Undo complete: restored {restored} file(s)."
        if errors:
            summary += f" {len(errors)} couldn't be restored."
        self.summaryText.set(summary)
        self.updateUndoButton()

        if errors:
            messagebox.showwarning("Undo", "\n".join(f"{name}: {error}" for name, error in errors[:10]))


#start the program
if __name__ == "__main__":
    root = tk.Tk()
    FileOrganizerApp(root)
    root.mainloop()
