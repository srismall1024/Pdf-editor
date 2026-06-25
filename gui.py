# gui.py
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pdf_tools import (
    merge_pdfs, split_pdf, extract_text, extract_pages, add_watermark
)
import os
import base64
import io

# Try to import TkinterDnD (optional). If not available, drag-n-drop is disabled.
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_AVAILABLE = True
except Exception:
    DND_AVAILABLE = False

# -------------------------
# Embedded tiny PNG icon (16x16), base64 placeholder
# -------------------------
_ICON_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAQAAAC1+jfqAAAAK0lEQVR4AWP4"
    "/w8wMDAw8P///xkYGBgY2BgYGBgYGRgYGBgAAJ0kQm6/5W0AAAAASUVORK5CYII="
)
def _load_icon(root):
    try:
        b = base64.b64decode(_ICON_PNG_B64)
        img = tk.PhotoImage(data=b)
        root.iconphoto(False, img)
    except Exception:
        pass

# -------------------------
# Rounded Button using Canvas
# -------------------------
class RoundedButton(tk.Canvas):
    def __init__(self, parent, text="", radius=12, padding=10, command=None,
                 bg="#4a90e2", fg="white", hoverbg=None, font=("Segoe UI", 10, "bold"), **kw):
        super().__init__(parent, highlightthickness=0, bg=parent["bg"], **kw)
        self.command = command
        self.radius = radius
        self.padding = padding
        self.bg = bg
        self.fg = fg
        self.hoverbg = hoverbg or self._shade(bg, -0.08)
        self.font = font
        self.text = text
        self._width = 220
        self._height = 40
        self.configure(width=self._width, height=self._height)
        self._draw(bg)
        self.bind("<Button-1>", self._on_click)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def _draw(self, color):
        self.delete("all")
        w, h, r = self._width, self._height, self.radius
        # rounded rectangle
        self.create_arc((0,0,r*2,r*2), start=90, extent=90, fill=color, outline=color)
        self.create_arc((w-2*r,0,w,2*r), start=0, extent=90, fill=color, outline=color)
        self.create_arc((0,h-2*r,2*r,h), start=180, extent=90, fill=color, outline=color)
        self.create_arc((w-2*r,h-2*r,w,h), start=270, extent=90, fill=color, outline=color)
        self.create_rectangle((r,0,w-r,h), fill=color, outline=color)
        self.create_rectangle((0,r,w,h-r), fill=color, outline=color)
        self.create_text(w//2, h//2, text=self.text, fill=self.fg, font=self.font)

    def _on_click(self, event):
        if self.command:
            self.command()
    def _on_enter(self, event):
        # animated hover: quick color transition loop (simple)
        self._draw(self.hoverbg)
    def _on_leave(self, event):
        self._draw(self.bg)

    @staticmethod
    def _shade(hex_color, percent):
        # hex_color like "#rrggbb"; percent negative darkens, positive lightens
        hex_color = hex_color.lstrip("#")
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        def clamp(x): return max(0, min(int(x),255))
        r = clamp(r + r*percent)
        g = clamp(g + g*percent)
        b = clamp(b + b*percent)
        return f"#{r:02x}{g:02x}{b:02x}"

# -------------------------
# Themes
# -------------------------
THEMES = {
    "Blue": {
        "bg": "#f0f6ff", "panel": "#ffffff", "accent": "#4a90e2", "fg": "#0f1724"
    },
    "Purple": {
        "bg": "#fbf7ff", "panel": "#ffffff", "accent": "#7b61ff", "fg": "#0f1724"
    },
    "Green": {
        "bg": "#f7fff5", "panel": "#ffffff", "accent": "#2fb86a", "fg": "#0f1724"
    },
    "Red": {
        "bg": "#fff6f6", "panel": "#ffffff", "accent": "#e05b4a", "fg": "#0f1724"
    },
    "Minimal": {
        "bg": "#ffffff", "panel": "#f7f7f7", "accent": "#222222", "fg": "#111111"
    },
    "Dark": {
        "bg": "#1f2937", "panel": "#111827", "accent": "#2563eb", "fg": "#e5e7eb"
    }
}

# -------------------------
# Main GUI Class
# -------------------------
class PDFEditorGUI:
    def __init__(self, root):
        # root may be Tk or TkinterDnD.Tk
        self.root = root
        self.root.title("PDF Merger & Editor")
        self.root.geometry("900x600")
        self.root.minsize(800,500)

        _load_icon(self.root)

        # state
        self.file_list = []  # list of file paths
        self.theme_name = "Blue"
        self.dark_mode = False
        self.dnd_enabled = DND_AVAILABLE
        self.split_pdf_path = None

        # top-level layout: sidebar (left) + workspace (right)
        self._apply_theme(self.theme_name)
        self._build_sidebar()
        self._build_workspace()
        self._build_statusbar()

        # If DND available, enable dropping
        if self.dnd_enabled:
            try:
                self.root.drop_target_register(DND_FILES)
                self.root.dnd_bind('<<Drop>>', self._on_drop)
            except Exception:
                self.dnd_enabled = False

    # -------------------------
    # Theme application
    # -------------------------
    def _apply_theme(self, name):
        self.colors = THEMES.get(name, THEMES["Blue"])
        bg = self.colors["bg"]
        self.root.configure(bg=bg)
        # configure default style for ttk widgets
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TLabel", background=self.colors["bg"], foreground=self.colors["fg"], font=("Segoe UI", 10))
        style.configure("TFrame", background=self.colors["bg"])
        style.configure("Card.TFrame", background=self.colors["panel"])
        style.configure("Accent.TLabel", foreground=self.colors["accent"])
        style.configure("TEntry", fieldbackground=self.colors["panel"], foreground=self.colors["fg"])
        style.configure("TButton", background=self.colors["accent"], foreground="white", padding=6)

    # -------------------------
    # Build sidebar
    # -------------------------
    def _build_sidebar(self):
        sidebar = tk.Frame(self.root, bg=self.colors["panel"], width=240)
        sidebar.pack(side="left", fill="y", padx=16, pady=16)
        sidebar.pack_propagate(False)

        # Logo / Title
        logo_frame = tk.Frame(sidebar, bg=self.colors["panel"])
        logo_frame.pack(pady=(6,12))
        try:
            # small banner using label (we already set window icon)
            lbl = tk.Label(logo_frame, text="📚 PDF Editor", font=("Segoe UI", 16, "bold"), bg=self.colors["panel"], fg=self.colors["accent"])
            lbl.pack()
        except Exception:
            pass

        # Drag & Drop info
        dnd_text = "Drag & drop supported" if self.dnd_enabled else "Drag & drop not available"
        self.dnd_label = tk.Label(sidebar, text=dnd_text, bg=self.colors["panel"], fg=self.colors["fg"], font=("Segoe UI",9))
        self.dnd_label.pack(pady=(0,10))

        # Add files listbox inside a card
        files_card = ttk.Frame(sidebar, style="Card.TFrame")
        files_card.pack(fill="both", expand=True, pady=6)
        files_card.pack_propagate(False)

        header = tk.Label(files_card, text="Files to merge", bg=self.colors["panel"], fg=self.colors["fg"], font=("Segoe UI", 11, "bold"))
        header.pack(pady=(8,4))
        self.listbox = tk.Listbox(files_card, bg=self.colors["panel"], fg=self.colors["fg"], bd=0, highlightthickness=0, selectbackground=self.colors["accent"])
        self.listbox.pack(fill="both", expand=True, padx=10, pady=6)

        # Remove / Clear buttons
        btn_row = tk.Frame(sidebar, bg=self.colors["panel"])
        btn_row.pack(pady=8)
        rb1 = RoundedButton(btn_row, text="Add Files", bg=self.colors["accent"], hoverbg=None, command=self._add_files)
        rb1.pack(side="left", padx=6)
        rb2 = RoundedButton(btn_row, text="Remove Selected", bg="#ef4444", hoverbg=None, command=self._remove_selected)
        rb2.pack(side="left", padx=6)

        rb3 = RoundedButton(sidebar, text="Clear All", bg="#9ca3af", hoverbg=None, command=self._clear_all)
        rb3.pack(pady=(6,2))

        # Theme selection
        tk.Label(sidebar, text="Theme", bg=self.colors["panel"], fg=self.colors["fg"], font=("Segoe UI", 10, "bold")).pack(pady=(8,2))
        theme_box = ttk.Combobox(sidebar, values=list(THEMES.keys()), state="readonly")
        theme_box.set(self.theme_name)
        theme_box.pack(padx=8, pady=(0,6))
        theme_box.bind("<<ComboboxSelected>>", lambda e: self._change_theme(theme_box.get()))

        # Dark mode toggle
        self.dark_var = tk.BooleanVar(value=False)
        dm = ttk.Checkbutton(sidebar, text="Dark Mode", variable=self.dark_var, command=self._toggle_dark_mode)
        dm.pack(pady=(4,10))

        # Spacer and credits
        tk.Label(sidebar, text=" ", bg=self.colors["panel"]).pack(expand=True)
        tk.Label(sidebar, text="Built with ❤️", bg=self.colors["panel"], fg=self.colors["fg"], font=("Segoe UI", 8)).pack(pady=(6,6))

    # -------------------------
    # Build main workspace (right)
    # -------------------------
    def _build_workspace(self):
        workspace = tk.Frame(self.root, bg=self.colors["bg"])
        workspace.pack(side="left", fill="both", expand=True, padx=(0,16), pady=16)

        # top controls row
        top_row = tk.Frame(workspace, bg=self.colors["bg"])
        top_row.pack(fill="x", pady=(4,8))

        # Merge button
        merge_btn = RoundedButton(top_row, text="Merge PDFs", bg=self.colors["accent"], hoverbg=None, command=self._merge_action)
        merge_btn.pack(side="left", padx=6)

        # Reorder button (opens reorder dialog)
        reorder_btn = RoundedButton(top_row, text="Reorder PDFs", bg="#10b981", command=self._reorder_dialog)
        reorder_btn.pack(side="left", padx=6)

        # Split
        split_btn = RoundedButton(top_row, text="Split PDF", bg="#f59e0b", command=self._open_split_window)
        split_btn.pack(side="left", padx=6)

        # Extract
        extract_btn = RoundedButton(top_row, text="Extract Text", bg="#7c3aed", command=self._extract_text_action)
        extract_btn.pack(side="left", padx=6)

        # Watermark
        watermark_btn = RoundedButton(top_row, text="Add Watermark", bg="#06b6d4", command=self._open_watermark_window)
        watermark_btn.pack(side="left", padx=6)

        # File drag/drop instructions area
        instr = tk.Label(workspace, text="You can drag & drop PDF files here (or use Add Files).", bg=self.colors["bg"], fg=self.colors["fg"])
        instr.pack(pady=(8,2))

        # big drop area card
        drop_card = ttk.Frame(workspace, style="Card.TFrame")
        drop_card.pack(fill="both", expand=True, pady=10)
        drop_card.pack_propagate(False)
        self.drop_area = tk.Label(drop_card, text="\n\nDrop PDFs Here\n\n", bg=self.colors["panel"], fg=self.colors["fg"], font=("Segoe UI", 14))
        self.drop_area.pack(expand=True, fill="both")

        # if DND available, bind the drop target to this widget as well
        if self.dnd_enabled:
            try:
                self.drop_area.drop_target_register(DND_FILES)
                self.drop_area.dnd_bind('<<Drop>>', self._on_drop_widget)
            except Exception:
                pass

    # -------------------------
    # Build status bar
    # -------------------------
    def _build_statusbar(self):
        status = tk.Frame(self.root, bg=self.colors["panel"], height=28)
        status.pack(side="bottom", fill="x")
        self.status_label = tk.Label(status, text="Ready", bg=self.colors["panel"], fg=self.colors["fg"], font=("Segoe UI", 9))
        self.status_label.pack(side="left", padx=10)

    # -------------------------
    # File list management
    # -------------------------
    def _add_files(self):
        files = filedialog.askopenfilenames(title="Select PDFs", filetypes=[("PDF files", "*.pdf")])
        if files:
            for f in files:
                if f not in self.file_list:
                    self.file_list.append(f)
                    self.listbox.insert("end", os.path.basename(f))
            self._set_status(f"Added {len(files)} file(s)")

    def _remove_selected(self):
        sel = self.listbox.curselection()
        if not sel:
            messagebox.showinfo("Info", "No selection")
            return
        # remove in reverse to keep indices correct
        for i in reversed(sel):
            self.listbox.delete(i)
            del self.file_list[i]
        self._set_status("Removed selected")

    def _clear_all(self):
        self.listbox.delete(0, "end")
        self.file_list.clear()
        self._set_status("Cleared all files")

    # -------------------------
    # Merge action
    # -------------------------
    def _merge_action(self):
        if not self.file_list:
            messagebox.showwarning("Warning", "No files to merge")
            return
        out = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")], title="Save merged PDF as")
        if not out:
            return
        ok, msg = merge_pdfs(self.file_list, out)
        messagebox.showinfo("Merge", msg)
        self._set_status(msg)

    # -------------------------
    # Reorder dialog
    # -------------------------
    def _reorder_dialog(self):
        if not self.file_list:
            messagebox.showwarning("Warning", "No files to reorder")
            return
        win = tk.Toplevel(self.root)
        win.title("Reorder Files")
        win.geometry("400x380")
        win.configure(bg=self.colors["bg"])
        lb = tk.Listbox(win)
        lb.pack(fill="both", expand=True, padx=10, pady=10)
        for f in self.file_list:
            lb.insert("end", os.path.basename(f))

        def move_up():
            sel = lb.curselection()
            if not sel: return
            i = sel[0]
            if i == 0: return
            self.file_list[i-1], self.file_list[i] = self.file_list[i], self.file_list[i-1]
            item = lb.get(i)
            lb.delete(i)
            lb.insert(i-1, item)
            lb.selection_set(i-1)
        def move_down():
            sel = lb.curselection()
            if not sel: return
            i = sel[0]
            if i == lb.size()-1: return
            self.file_list[i+1], self.file_list[i] = self.file_list[i], self.file_list[i+1]
            item = lb.get(i)
            lb.delete(i)
            lb.insert(i+1, item)
            lb.selection_set(i+1)

        bup = RoundedButton(win, text="Move Up", bg="#60a5fa", command=move_up)
        bup.pack(side="left", padx=8, pady=6)
        bdown = RoundedButton(win, text="Move Down", bg="#60a5fa", command=move_down)
        bdown.pack(side="left", padx=8, pady=6)

    # -------------------------
    # Split window
    # -------------------------
    def _open_split_window(self):
        win = tk.Toplevel(self.root)
        win.title("Split PDF")
        win.geometry("420x220")
        win.configure(bg=self.colors["bg"])

        tk.Label(win, text="Select PDF to split:", bg=self.colors["bg"], fg=self.colors["fg"]).pack(pady=(10,4))
        sel_btn = RoundedButton(win, text="Choose PDF", bg=self.colors["accent"], command=lambda: self._choose_split_file(win))
        sel_btn.pack(pady=6)
        self.split_label = tk.Label(win, text="", bg=self.colors["bg"], fg=self.colors["fg"])
        self.split_label.pack()

        frame = tk.Frame(win, bg=self.colors["bg"])
        frame.pack(pady=8)
        tk.Label(frame, text="Pages per file:", bg=self.colors["bg"], fg=self.colors["fg"]).grid(row=0, column=0, padx=6, pady=4)
        pages_entry = ttk.Entry(frame)
        pages_entry.grid(row=0, column=1, padx=6, pady=4)

        def do_split():
            if not hasattr(self, "split_pdf_path") or not self.split_pdf_path:
                messagebox.showwarning("Warning", "No file selected")
                return
            try:
                n = int(pages_entry.get())
            except Exception:
                messagebox.showerror("Error", "Invalid pages per file")
                return
            prefix = filedialog.asksaveasfilename(defaultextension=".pdf", title="Choose output prefix (will append _partN)")
            if not prefix:
                return
            prefix = prefix.replace(".pdf", "")
            ok, msg = split_pdf(self.split_pdf_path, prefix, n)
            messagebox.showinfo("Split", msg)
            self._set_status(msg)

        do_btn = RoundedButton(win, text="Split", bg="#f97316", command=do_split)
        do_btn.pack(pady=6)

    def _choose_split_file(self, win):
        f = filedialog.askopenfilename(filetypes=[("PDF files", "*.pdf")])
        if f:
            self.split_pdf_path = f
            self.split_label.config(text=os.path.basename(f))

    # -------------------------
    # Extract text action
    # -------------------------
    def _extract_text_action(self):
        f = filedialog.askopenfilename(filetypes=[("PDF files", "*.pdf")])
        if not f:
            return
        ok, out = extract_text(f)
        if not ok:
            messagebox.showerror("Error", out)
            return
        # show in scrolled text
        win = tk.Toplevel(self.root)
        win.title("Extracted Text")
        win.geometry("700x500")
        txt = tk.Text(win, wrap="word")
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", out)

    # -------------------------
    # Watermark window
    # -------------------------
    def _open_watermark_window(self):
        win = tk.Toplevel(self.root)
        win.title("Add Watermark")
        win.geometry("420x240")
        win.configure(bg=self.colors["bg"])

        tk.Label(win, text="Select target PDF:", bg=self.colors["bg"], fg=self.colors["fg"]).pack(pady=6)
        sel1 = RoundedButton(win, text="Choose PDF", bg=self.colors["accent"], command=lambda: setattr(self, "wm_target", filedialog.askopenfilename(filetypes=[("PDF", "*.pdf")])))
        sel1.pack(pady=6)
        tk.Label(win, text="Select watermark PDF (first page will be used):", bg=self.colors["bg"], fg=self.colors["fg"]).pack(pady=6)
        sel2 = RoundedButton(win, text="Choose Watermark PDF", bg="#06b6d4", command=lambda: setattr(self, "wm_file", filedialog.askopenfilename(filetypes=[("PDF", "*.pdf")])))
        sel2.pack(pady=6)

        def do_wm():
            if not hasattr(self, "wm_target") or not getattr(self, "wm_target"):
                messagebox.showwarning("Warning", "No target PDF")
                return
            if not hasattr(self, "wm_file") or not getattr(self, "wm_file"):
                messagebox.showwarning("Warning", "No watermark PDF")
                return
            out = filedialog.asksaveasfilename(defaultextension=".pdf")
            if not out:
                return
            ok, msg = add_watermark(self.wm_target, self.wm_file, out)
            messagebox.showinfo("Watermark", msg)
            self._set_status(msg)
        run_btn = RoundedButton(win, text="Apply Watermark", bg="#06b6d4", command=do_wm)
        run_btn.pack(pady=8)

    # -------------------------
    # Drag & Drop handlers
    # -------------------------
    def _on_drop(self, event):
        # root-level drop: event.data includes file(s). Normalize and add.
        data = event.data
        files = self._parse_drop_files(data)
        self._add_dropped_files(files)

    def _on_drop_widget(self, event):
        data = event.data
        files = self._parse_drop_files(data)
        self._add_dropped_files(files)

    def _parse_drop_files(self, data):
        # data may look like: "{C:/path/file.pdf} {C:/path/2.pdf}" or "C:/path/file.pdf"
        # split by whitespace but preserve braces
        items = []
        cur = ""
        in_brace = False
        for ch in data:
            if ch == "{":
                in_brace = True
                cur = ""
            elif ch == "}":
                in_brace = False
                items.append(cur)
                cur = ""
            elif ch.isspace() and not in_brace:
                if cur:
                    items.append(cur)
                    cur = ""
            else:
                cur += ch
        if cur:
            items.append(cur)
        # filter only pdfs
        items = [i for i in items if i.lower().endswith(".pdf")]
        return items

    def _add_dropped_files(self, files):
        added = 0
        for f in files:
            if f not in self.file_list:
                self.file_list.append(f)
                self.listbox.insert("end", os.path.basename(f))
                added += 1
        self._set_status(f"Added {added} dropped file(s)")

    # -------------------------
    # Utility functions
    # -------------------------
    def _set_status(self, text):
        self.status_label.config(text=text)

    def _change_theme(self, name):
        self.theme_name = name
        self._apply_theme(name)
        self._set_status(f"Theme changed: {name}")

    def _toggle_dark_mode(self):
        self.dark_mode = self.dark_var.get()
        if self.dark_mode:
            self._apply_theme("Dark")
        else:
            self._apply_theme(self.theme_name)
        self._set_status("Dark mode toggled" if self.dark_mode else "Dark mode off")
