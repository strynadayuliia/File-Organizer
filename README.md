# File-Organizer
A python desktop app that sorts messy folders into categories, with preview and undo.
A simple desktop app that tidies a messy folder, such as desktop or downloads, by sorting its files into category folders. 

## Preview
![Smart File Organizer showing a preview of files to be sorted](preview.png)

## How it works 
1) choose a folder
2) click "preview" to see where each file would go. Nothing is moved yet
3) untick "preview mode" and click **"organize now"**
4) changed your mind? Click **"undo last run"**

Files are sorted by their extension into: documents, images, videos, music, archives, code, installers and others.

## Safety
- Existing files are not overwritten; duplicates get _1, _2 and so on
- Existing subfolders, hidden files and shortcuts created as symlinks are left alone
- Your home folder, drive root and Python's folder can't be organised
- Every move is logged

## Installation
1) Install Python 3.8 or newer. (on Windows, tick **Add Python to PATH** if the installer offers it)
2) On this GitHub page, click **Code**, then **Download ZIP**
3) Unzip the download
5) Open a terminal in the unzipped folder and run: python file_organizer.py
 - On Mac or Linux, use 'python3' instead of 'python'

No extra packages are needed. On some Linux systems you may need to install
Tkinter first, for example: 'sudo apt install python3-tk'
