import tkinter as tk
import threading
import itertools
import time

def show_loading_transition(root, message="Đang tải...", duration=1.2, callback=None):
    """
    Hiển thị popup loading trên root, sau duration gọi callback.
    """
    loading = tk.Toplevel(root)
    loading.overrideredirect(True)
    loading.attributes("-topmost", True)
    loading.configure(bg="#0d0d0d")

    w, h = 400, 180
    x = root.winfo_screenwidth() // 2 - w // 2
    y = root.winfo_screenheight() // 2 - h // 2
    loading.geometry(f"{w}x{h}+{x}+{y}")

    tk.Label(loading, text=message, font=("Segoe UI", 18, "bold"), fg="white", bg="#0d0d0d").pack(pady=20)
    icon = tk.Label(loading, text="⏳", font=("Segoe UI", 50), fg="white", bg="#0d0d0d")
    icon.pack()

    def animate():
        for f in itertools.cycle(["⏳", "⌛"]):
            if not loading.winfo_exists():
                break
            icon.config(text=f)
            time.sleep(0.4)

    threading.Thread(target=animate, daemon=True).start()

    def finish():
        time.sleep(duration)
        if loading.winfo_exists():
            loading.destroy()
        if callback:
            root.after(0, callback)  # đảm bảo callback chạy trên main thread

    threading.Thread(target=finish, daemon=True).start()

