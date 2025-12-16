import tkinter as tk
import subprocess
import sys
from utils import show_loading_transition

class GuideScreen:
    def __init__(self, root):
        self.root = root
        self.root.title("HOW TO USE")
        self.root.attributes("-fullscreen", True)
        self.root.configure(bg="#0d0d0d")

        # ====== LIST SLIDES ======
        self.slides = [
            "📘 GIỚI THIỆU\n\n"
            "Ứng dụng giúp giám sát tài xế thời gian thực:\n"
            "• Nhận diện buồn ngủ.\n"
            "• Nhận diện nhìn chỗ khác.\n"
            "• Nhận diện khi không còn trong màn hình.\n"
            "• Cảnh báo âm thanh.\n"
            "• Lưu lịch sử hoạt động.\n",

            "⚙️ CÁCH SỬ DỤNG\n\n"
            "1. Nhấn START để bắt đầu sử dụng:\n"
            "     • START: bật camera và bắt đầu giám sát.\n"
            "     • PAUSE: tạm dừng cảnh báo.\n"
            "     • EXIT: quay lại màn hình chính.\n"
            "2. EVENT LOG sẽ hiển thị trạng thái mới nhất.\n"
            "3. Khi có cảnh báo, hãy tập trung lại hoặc nghỉ ngơi.\n",

            "⚠️ LƯU Ý KHI DÙNG\n\n"
            "• Đảm bảo ánh sáng đủ để nhận diện chính xác.\n"
            "• Không che webcam.\n"
            "• Nên đặt thiết bị ở vị trí cố định.\n"
            "• Bấm PAUSE để dừng lại khi không sử dụng.\n"
            "• Có thể nhấn ESC để thoát fullscreen.\n"
            "• Đảm bảo webcam sạch và không bị chắn bởi vật thể nào.\n"
        ]
        self.current = 0

        # ===== CONTAINER =====
        self.container = tk.Frame(root, bg="#0d0d0d")
        self.container.pack(expand=True, fill="both")

        # TEXT AREA
        self.text_label = tk.Label(
            self.container,
            text=self.slides[self.current],
            font=("Segoe UI", 28),
            fg="white",
            bg="#0d0d0d",
            justify="left",
            wraplength=root.winfo_screenwidth() - 300
        )
        self.text_label.pack(pady=80)

        # ===== DOTS INDICATOR =====
        self.dots_frame = tk.Frame(self.container, bg="#0d0d0d")
        self.dots_frame.pack()
        self.draw_dots()

        # ===== CIRCLE ARROW BUTTONS =====
        self.create_circle_arrow(self.container, "left", x=80, y=root.winfo_screenheight()/2,
                                 diameter=80, bg="#1b1b1b", fg="white", command=self.prev_slide)

        self.create_circle_arrow(self.container, "right", x=root.winfo_screenwidth()-80, y=root.winfo_screenheight()/2,
                                 diameter=80, bg="#1b1b1b", fg="white", command=self.next_slide)

        # ===== CLOSE BUTTON =====
        self.create_round_button(
            parent=self.container,
            text="EXIT",
            bg="#6D7276",
            fg="white",
            font=("Segoe UI", 24, "bold"),cd
            width=260,
            height=70,
            radius=12,
            command=self.back_to_main
        )

        # ESC để đóng
        root.bind("<Escape>", lambda e: self.back_to_main())

    # ==========================================================
    def draw_dots(self):
        for widget in self.dots_frame.winfo_children():
            widget.destroy()
        for i in range(len(self.slides)):
            color = "white" if i == self.current else "#555555"
            dot = tk.Label(
                self.dots_frame, text="●",
                font=("Segoe UI", 20, "bold"),
                fg=color, bg="#0d0d0d"
            )
            dot.pack(side="left", padx=6)

    # ==========================================================
    def create_circle_arrow(self, parent, direction, x, y, diameter, bg, fg, command):
        """
        Tạo nút tròn với tam giác cân chỉ hướng ở giữa.
        - direction: "left" hoặc "right"
        """
        canvas = tk.Canvas(parent, width=diameter, height=diameter, bg=parent['bg'], highlightthickness=0)
        canvas.place(x=x, y=y, anchor="center")

        # Vẽ hình tròn
        circle = canvas.create_oval(0, 0, diameter, diameter, fill=bg, outline=bg)

        # Tọa độ trung tâm
        cx, cy = diameter/2, diameter/2
        half_base = diameter * 0.12  # nửa chiều rộng đáy tam giác
        height = diameter * 0.25      # chiều cao tam giác

        if direction == "left":
            points = [
                cx - height/2, cy,             # đầu nhọn sang trái
                cx + height/2, cy - half_base, # đáy trên
                cx + height/2, cy + half_base  # đáy dưới
            ]
        else:  # direction == "right"
            points = [
                cx + height/2, cy,             # đầu nhọn sang phải
                cx - height/2, cy - half_base, # đáy trên
                cx - height/2, cy + half_base  # đáy dưới
            ]

        canvas.create_polygon(points, fill=fg, outline=fg)

        # Hover effect
        def on_enter(e):
            canvas.itemconfig(circle, fill="#2c2c2c")
        def on_leave(e):
            canvas.itemconfig(circle, fill=bg)

        canvas.bind("<Enter>", on_enter)
        canvas.bind("<Leave>", on_leave)
        canvas.bind("<Button-1>", lambda e: command())


    # ==========================================================
    def create_round_button(self, parent, text, bg, fg, font, width, height, radius=12, command=None):
        """
        Tạo nút bo tròn nhẹ trên canvas.
        - radius: độ bo góc (mặc định 12, ít bo)
        - command: hàm gọi khi click
        """
        canvas = tk.Canvas(parent, width=width, height=height, highlightthickness=0, bg=parent['bg'])
        canvas.pack(pady=15)

        def draw_button(color):
            canvas.delete("all")
            r = radius
            w, h = width, height

            # 1. 4 góc bo tròn
            canvas.create_arc(0, 0, 2*r, 2*r, start=90, extent=90, fill=color, outline=color)  # góc trái trên
            canvas.create_arc(w-2*r, 0, w, 2*r, start=0, extent=90, fill=color, outline=color)  # góc phải trên
            canvas.create_arc(0, h-2*r, 2*r, h, start=180, extent=90, fill=color, outline=color)  # góc trái dưới
            canvas.create_arc(w-2*r, h-2*r, w, h, start=270, extent=90, fill=color, outline=color)  # góc phải dưới

            # 2. 4 cạnh thẳng nối các góc
            canvas.create_rectangle(r, 0, w-r, h, fill=color, outline=color)
            canvas.create_rectangle(0, r, w, h-r, fill=color, outline=color)

            # 3. Text ở giữa
            canvas.create_text(w/2, h/2, text=text, fill=fg, font=font)

        draw_button(bg)

        # Hover effect: làm sáng màu khi rê chuột
        def lighten(color):
            color = color.lstrip("#")
            r = min(255, int(color[0:2], 16) + 20)
            g = min(255, int(color[2:4], 16) + 20)
            b = min(255, int(color[4:6], 16) + 20)
            return f"#{r:02x}{g:02x}{b:02x}"

        def on_enter(e):
            draw_button(lighten(bg))
        def on_leave(e):
            draw_button(bg)
        def on_click(e):
            if command:
                command()

        canvas.bind("<Enter>", on_enter)
        canvas.bind("<Leave>", on_leave)
        canvas.bind("<Button-1>", on_click)

    # ==========================================================
    def prev_slide(self):
        if self.current > 0:
            self.current -= 1
            self.update_slide()

    def next_slide(self):
        if self.current < len(self.slides) - 1:
            self.current += 1
            self.update_slide()

    # ==========================================================
    def update_slide(self):
        self.text_label.config(text=self.slides[self.current])
        self.draw_dots()

    # ==========================================================
    def back_to_main(self):
        def start_main():
            for w in self.root.winfo_children():
                w.destroy()
            from mainscreen import MainScreen
            MainScreen(self.root)
        show_loading_transition(self.root, "Đang quay về menu chính...", duration=0.5, callback=start_main)


if __name__ == "__main__":
    root = tk.Tk()
    GuideScreen(root)
    root.mainloop()
