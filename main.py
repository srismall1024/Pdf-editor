# main.py
import tkinter as tk
from gui import PDFEditorGUI

# If tkinterdnd2 is installed and available, using TkinterDnD.Tk gives drag & drop support.
# If not installed, fallback to standard tk.Tk()
try:
    from tkinterdnd2 import TkinterDnD
    RootClass = TkinterDnD.Tk
except Exception:
    RootClass = tk.Tk

def main():
    root = RootClass()
    app = PDFEditorGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()
