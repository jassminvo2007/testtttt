import tkinter as tk
from tkinter import ttk
import subprocess
import sys
from utils import show_loading_transition

class MainScreen:
    def __init__(self, root):
        self.root = root
        self.root.title("DFT WARNING")
        self.root.attributes("-fullscreen", True)
        self.root.configure(bg="#1F252F")  # xanh đậm

        # =========================
        # Frame chính để căn giữa
        main_frame = tk.Frame(root, bg="#1F252F")
        main_frame.pack(expand=True)  # căn giữa theo chiều dọc và ngang

        # TIÊU ĐỀ
        title_frame = tk.Frame(main_frame, bg="#1F252F")
        title_frame.pack(pady=(0, 30))  # cách 40px giữa tiêu đề và nút đầu tiên

        # Các chữ trong tiêu đề
        tk.Label(
            title_frame, text="DFT",
            font=("Segoe UI", 70, "bold"),
            fg="white", bg="#1F252F"
        ).pack(side="left")

        tk.Label(
            title_frame, text=" WARNING",
            font=("Segoe UI", 70, "bold"),
            fg="#FF1A13", bg="#1F252F"
        ).pack(side="left")

        # Icon liên hệ
        self.create_contact_icon()

        # 3 NÚT BO GÓC MỚI
        self.create_round_button(main_frame, "START", "#2DA254", "white",
                         ("Segoe UI", 45, "bold"), 500, 110, 12, self.start_app)

        self.create_round_button(main_frame, "HOW TO USE", "#6D7276", "white",
                         ("Segoe UI", 30), 350, 90, 12, self.open_guide)

        self.create_round_button(main_frame, "EXIT", "#6D7276", "white",
                         ("Segoe UI", 30), 350, 90, 12, root.destroy)

    # =========================
    def create_round_button(self, parent, text, bg, fg, font, width, height, radius=12, command=None):
        canvas = tk.Canvas(parent, width=width, height=height, highlightthickness=0, bg="#1F252F")
        canvas.pack(pady=15)  # tăng khoảng cách giữa các nút

        def draw_button(color):
            canvas.delete("all")
            r = radius
            w, h = width, height
            # 4 góc bo tròn
            canvas.create_arc(0, 0, 2*r, 2*r, start=90, extent=90, fill=color, outline=color)
            canvas.create_arc(w-2*r, 0, w, 2*r, start=0, extent=90, fill=color, outline=color)
            canvas.create_arc(0, h-2*r, 2*r, h, start=180, extent=90, fill=color, outline=color)
            canvas.create_arc(w-2*r, h-2*r, w, h, start=270, extent=90, fill=color, outline=color)
            # 4 cạnh nối
            canvas.create_rectangle(r, 0, w-r, h, fill=color, outline=color)
            canvas.create_rectangle(0, r, w, h-r, fill=color, outline=color)
            # Text giữa
            canvas.create_text(w/2, h/2, text=text, fill=fg, font=font)

        draw_button(bg)

        # Hover
        def lighten(color):
            color = color.lstrip("#")
            r = min(255, int(color[0:2], 16) + 35)
            g = min(255, int(color[2:4], 16) + 35)
            b = min(255, int(color[4:6], 16) + 35)
            return f"#{r:02x}{g:02x}{b:02x}"

        canvas.bind("<Enter>", lambda e: draw_button(lighten(bg)))
        canvas.bind("<Leave>", lambda e: draw_button(bg))
        canvas.bind("<Button-1>", lambda e: command())

    # =========================
    def start_app(self):
        def launch_driver():
            for w in self.root.winfo_children():
                w.destroy()
            from driver_app import DriverApp
            DriverApp(self.root)

        show_loading_transition(self.root, "Đang mở ứng dụng...", duration=1.2, callback=launch_driver)

    def open_guide(self):
        def start_guide():
            for w in self.root.winfo_children():
                w.destroy()
            from guide_screen import GuideScreen
            GuideScreen(self.root)

        show_loading_transition(self.root, "Đang mở hướng dẫn...", duration=0.5, callback=start_guide)

    # =========================
    # NÚT ICON TRÒN GÓC PHẢI
    def create_contact_icon(self):
        size = 110
        color = "#6D7276"

        self.icon_frame = tk.Frame(self.root, bg=self.root['bg'])
        self.icon_frame.place(relx=1.0, rely=1.0, anchor="se", x=-20, y=-20)

        self.icon_canvas = tk.Canvas(self.icon_frame, width=size, height=size, bg=self.root['bg'], highlightthickness=0)
        self.icon_canvas.pack()

        pad = 4
        self.circle = self.icon_canvas.create_oval(pad, pad, size - pad, size - pad, fill=color, outline="#6D7276", width=2)
        font_size = int(size * 0.45)
        self.icon_canvas.create_text(size/2, size/2, text="📞", font=("Segoe UI Emoji", font_size), fill="white")

        def on_enter(e):
            self.icon_canvas.itemconfig(self.circle, fill="#7a7a7a")
        def on_leave(e):
            self.icon_canvas.itemconfig(self.circle, fill=color)

        self.icon_canvas.bind("<Enter>", on_enter)
        self.icon_canvas.bind("<Leave>", on_leave)
        self.icon_canvas.bind("<Button-1>", self.toggle_contact_box)

    def toggle_contact_box(self, event=None):
        if hasattr(self, "contact_popup") and self.contact_popup.winfo_exists():
            self.contact_popup.destroy()
            return

        self.contact_popup = tk.Toplevel(self.root)
        self.contact_popup.overrideredirect(True)
        self.contact_popup.attributes("-topmost", True)
        self.contact_popup.configure(bg=self.root['bg'])

        fx = self.icon_frame.winfo_rootx()
        fy = self.icon_frame.winfo_rooty()

        popup_width = 400
        popup_height = 250

        popup_x = fx - popup_width
        popup_y = fy - popup_height

        screen_w = self.root.winfo_width()
        screen_h = self.root.winfo_height()
        if popup_y + popup_height > screen_h - 20:
            popup_y = screen_h - popup_height - 20

        self.contact_popup.geometry(f"{popup_width}x{popup_height}+{popup_x}+{popup_y}")

        c = tk.Canvas(self.contact_popup, width=popup_width, height=popup_height, bg=self.root['bg'], highlightthickness=0)
        c.pack()

        radius = 12
        # Vẽ bo tròn background
        c.create_arc(0, 0, 2*radius, 2*radius, start=90, extent=90, fill="#6D7276", outline="")
        c.create_arc(popup_width-2*radius, 0, popup_width, 2*radius, start=0, extent=90, fill="#6D7276", outline="")
        c.create_arc(0, popup_height-2*radius, 2*radius, popup_height, start=180, extent=90, fill="#6D7276", outline="")
        c.create_arc(popup_width-2*radius, popup_height-2*radius, popup_width, popup_height, start=270, extent=90, fill="#6D7276", outline="")
        c.create_rectangle(radius, 0, popup_width-radius, popup_height, fill="#6D7276", outline="")
        c.create_rectangle(0, radius, popup_width, popup_height-radius, fill="#6D7276", outline="")

        # Căn giữa chữ "LIÊN HỆ"
        c.create_text(popup_width//2, 40, text="LIÊN HỆ", font=("Segoe UI", 22, "bold"), fill="white")

        # Căn giữa phần thông tin dưới
        c.create_text(popup_width//2, popup_height//2,
                      text="• SĐT: 0342070426\n• Email: teamDFT@gmail.com\n• FB/IG: DFT Team AI\n• Kết nối 24/7",
                      font=("Segoe UI", 18),
                      fill="#e8e8e8", anchor="center")  # Cả chiều ngang và dọc

        def close_popup_outside(e):
            if not self.contact_popup.winfo_exists():
                return
            x1 = self.contact_popup.winfo_rootx()
            y1 = self.contact_popup.winfo_rooty()
            x2 = x1 + popup_width
            y2 = y1 + popup_height
            if not (x1 <= e.x_root <= x2 and y1 <= e.y_root <= y2):
                self.contact_popup.destroy()
                self.root.unbind("<Button-1>", self._close_bind)

        self._close_bind = self.root.bind("<Button-1>", close_popup_outside)




if __name__ == "__main__":
    root = tk.Tk()
    MainScreen(root)
    root.mainloop()
