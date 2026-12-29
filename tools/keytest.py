"""Shows what a key sends. Records only while this window is focused; closes after 2 non-modifier presses or 60 s."""
import sys
import tkinter as tk
MODS = {"Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R"}
seen = []
root = tk.Tk()
root.title("AKS068 key test")
root.geometry("640x260+400+300")
root.attributes("-topmost", True)
tk.Label(root, text="Click here, then press:\n" + (sys.argv[1] if len(sys.argv) > 1 else "1) the < > key    2) Shift + the < > key"), font=("Segoe UI", 16)).pack(pady=20)
out = tk.Label(root, text="waiting...", font=("Consolas", 13))
out.pack()
def on(e):
    line = f"vk=0x{e.keycode:02X} keysym={e.keysym} char={e.char!r} shift={bool(e.state & 1)}"
    print(line, flush=True)
    out.config(text=line)
    if e.keysym not in MODS:
        seen.append(line)
        if len(seen) >= 2:
            root.after(700, root.destroy)
    return "break"
root.bind("<KeyPress>", on)
root.after(60000, root.destroy)
root.after(200, root.focus_force)
root.mainloop()
print(f"done, {len(seen)} key presses recorded")
