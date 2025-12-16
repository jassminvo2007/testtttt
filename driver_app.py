import cv2
import threading
import time
import tkinter as tk
from tkinter import Label, Button
from PIL import Image, ImageTk
from driver_monitor import DriverMonitor
from utils import show_loading_transition


class DriverApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Driver Monitoring AI")

        # ===== FULLSCREEN ======
        self.root.attributes("-fullscreen", True)
        self.root.bind("<Escape>", lambda e: self.root.attributes("-fullscreen", False))

        # ===== Screen Size =====
        self.screen_w = self.root.winfo_screenwidth()
        self.screen_h = self.root.winfo_screenheight()

        # ===== DARK THEME =====
        self.bg_color = "#1F252F"         # nền đen
        self.panel_color = "#111111"      # panel xám đậm
        self.text_color = "#e8f0ff"       # trắng hơi xanh
        self.root.configure(bg=self.bg_color)

        self.monitor = DriverMonitor()
        self.cap = None
        self.running = False
        self.ret = False
        self.frame = None

        # ====== LAYOUT: CHIA ĐÔI MÀN HÌNH ======
        # TRÁI 60%, PHẢI 40% (log rộng hơn để không cắt chữ)
        self.left_width = int(self.screen_w * 0.60)
        self.right_width = self.screen_w - self.left_width

        # ----- LEFT PANE -----
        self.left_frame = tk.Frame(self.root, bg=self.bg_color)
        self.left_frame.place(x=0, y=0, width=self.left_width, height=self.screen_h)

        # Kích thước video (chiếm gần hết chiều ngang left_frame)
        self.video_w = self.left_width - 40
        self.video_h = int(self.screen_h * 0.65)

        # Khung video
        self.video_label = Label(self.left_frame, bg=self.panel_color)
        self.video_label.place(x=20, y=20,
                               width=self.video_w,
                               height=self.video_h)

        # STATE
        self.state_label = Label(
            self.left_frame,
            text="STATE: ---",
            font=("Segoe UI", 24, "bold"),
            fg=self.text_color,
            bg=self.bg_color
        )
        self.state_label.place(x=30, y=self.video_h + 40)

        # BLINK INFO
        self.blink_label = Label(
            self.left_frame,
            text="Blinks(60s): 0  |  Rate: 0/min",
            font=("Segoe UI", 18, "bold"),
            fg="#bdc3c7",
            bg=self.bg_color
        )
        self.blink_label.place(x=30, y=self.video_h + 90)

        # WARNING (to, dễ thấy)
        self.warning_label = Label(
            self.left_frame,
            text="",
            font=("Segoe UI", 30, "bold"),
            fg="red",
            bg=self.bg_color
        )
        self.warning_label.place(x=30, y=self.video_h + 140)

        # ----- RIGHT PANE -----
        self.right_frame = tk.Frame(self.root, bg=self.bg_color)
        self.right_frame.place(x=self.left_width, y=0,
                               width=self.right_width, height=self.screen_h)

        # Cấu hình grid cho right_frame
        self.right_frame.rowconfigure(1, weight=1)   # log giãn theo chiều dọc
        self.right_frame.columnconfigure(0, weight=1)

        # Tiêu đề log
        self.log_title_label = Label(
            self.right_frame,
            text="EVENT LOG (LATEST STATES)",
            font=("Segoe UI", 16, "bold"),
            fg="#95a5a6",
            bg=self.bg_color
        )
        self.log_title_label.grid(row=0, column=0, columnspan=2,
                                  sticky="w", padx=10, pady=(20, 5))

        # ==== TEXT + SCROLLBAR hiển thị log (TỰ XUỐNG DÒNG) ====
        self.log_text = tk.Text(
            self.right_frame,
            font=("Consolas", 11),
            fg="#ecf0f1",
            bg=self.panel_color,
            wrap="word",             # ⬅️ tự xuống dòng theo từ, không cắt chữ
            borderwidth=0,
            highlightthickness=1
        )
        self.log_scrollbar = tk.Scrollbar(
            self.right_frame, orient="vertical",
            command=self.log_text.yview
        )
        self.log_text.config(yscrollcommand=self.log_scrollbar.set)

        self.log_text.grid(row=1, column=0,
                           sticky="nsew",
                           padx=(10, 0), pady=(0, 10))
        self.log_scrollbar.grid(row=1, column=1,
                                sticky="ns",
                                padx=(0, 10), pady=(0, 10))

        # Cho log chỉ đọc (read-only feel)
        self.log_text.config(state="disabled")

        # Frame chứa 3 nút ở dưới cùng bên phải
        self.button_frame = tk.Frame(self.right_frame, bg=self.bg_color)
        self.button_frame.grid(row=2, column=0, columnspan=2,
                               pady=(10, 20))

        # ==============================
        # Buttons (Dark modern style)
        # ==============================
        self.mk_btn = lambda text, color, cmd: Button(
            self.button_frame, text=text, command=cmd,
            width=10, font=("Segoe UI", 16, "bold"),
            fg="#ffffff", bg=color, activebackground=color,
            borderwidth=0, relief="flat", highlightthickness=0
        )

        # START
        self.btn_start = self.mk_btn("START", "#27ae60", self.start_camera)
        self.btn_start.pack(side="left", padx=10)

        # PAUSE
        self.btn_pause = self.mk_btn("PAUSE", "#f1c40f", self.toggle_pause)
        self.btn_pause.pack(side="left", padx=10)

        # EXIT
        self.btn_exit = self.mk_btn("EXIT", "#2980b9", self.exit_app)
        self.btn_exit.pack(side="left", padx=10)

        # Đếm số dòng log của **session hiện tại**
        self.log_line_count = 0
        # Vị trí bắt đầu của session hiện tại trong history.txt
        self.log_start_index = None

        # Bắt đầu loop cập nhật log
        self.update_log_list()

    # =====================================================
    def start_camera(self):
        if self.running:
            return

        self.cap = cv2.VideoCapture(0)
        self.running = True

        threading.Thread(target=self.process_camera, daemon=True).start()
        self.update_frame()

    # =====================================================
    def process_camera(self):
        while self.running:
            self.ret, self.frame = self.cap.read()

    # =====================================================
    def update_frame(self):
        if self.running and self.ret:

            state, lost = self.monitor.update(self.frame)

            now = time.time()
            danger_active = (lost > self.monitor.LOOK_AWAY_TIME) and \
                            (now < self.monitor.danger_alarm_end)
            fatigue_active = self.monitor.fatigue_alarm_active()

            if not self.monitor.paused:
                if danger_active or fatigue_active:
                    self.monitor.alarm_on_fn()
                else:
                    self.monitor.alarm_off_fn()
            else:
                self.monitor.alarm_off_fn()

            # ===== ƯU TIÊN HIỂN THỊ: DANGER > TIRED > NORMAL =====
            if danger_active:
                disp_state = state
                color = "#2ecc71" if state == "OK" else "#e74c3c"
            elif fatigue_active:
                disp_state = "TIRED"
                color = "#f1c40f"
            else:
                disp_state = state
                color = "#2ecc71" if state == "OK" else "#e74c3c"

            self.state_label.config(text=f"STATE: {disp_state}", fg=color)

            # ===== HIỂN THỊ BLINKS(60s) & RATE =====
            self.blink_label.config(
                text=f"Blinks(60s): {self.monitor.blink_in_window}  |  "
                     f"Rate: {self.monitor.blink_rate:.0f}/min"
            )

            # ===== WARNING TEXT =====
            if danger_active:
                self.warning_label.config(
                    text=f"⚠ WARNING: {state}",
                    fg="#ff3333"
                )
            elif fatigue_active:
                self.warning_label.config(
                    text="⚠ TIRED: Blink rate abnormal",
                    fg="#f1c40f"
                )
            else:
                self.warning_label.config(text="")

            # ----- Display video -----
            img = cv2.cvtColor(self.frame, cv2.COLOR_BGR2RGB)
            img = cv2.resize(img, (self.video_w, self.video_h))
            img = ImageTk.PhotoImage(Image.fromarray(img))

            self.video_label.imgtk = img
            self.video_label.config(image=img)

        self.root.after(10, self.update_frame)

    # =====================================================
    def update_log_list(self):
        try:
            with open("history.txt", "r", encoding="utf-8") as f:
                lines = f.read().strip().splitlines()
        except FileNotFoundError:
            lines = []
        except Exception as e:
            lines = [f"(log error: {e})"]

        # Xác định vị trí bắt đầu session hiện tại
        if self.log_start_index is None:
            start_idx = -1
            for i, line in enumerate(lines):
                if "=== NEW SESSION START" in line:
                    start_idx = i
            self.log_start_index = start_idx + 1
            self.log_line_count = 0

            # clear text
            self.log_text.config(state="normal")
            self.log_text.delete("1.0", "end")
            self.log_text.config(state="disabled")

        session_lines = lines[self.log_start_index:]

        if len(session_lines) > self.log_line_count:
            new_lines = session_lines[self.log_line_count:]

            self.log_text.config(state="normal")
            for line in new_lines:
                self.log_text.insert("end", line + "\n")
            # auto scroll xuống cuối
            self.log_text.see("end")
            self.log_text.config(state="disabled")

            self.log_line_count = len(session_lines)

        self.root.after(1000, self.update_log_list)

    # =====================================================
    def stop_camera(self):
        self.running = False
        self.monitor.alarm_off_fn()
        # Reset toàn bộ timer / blink counter để lần START sau “sạch” hơn
        self.monitor.reset_all()

        if self.cap:
            self.cap.release()
            self.cap = None

        self.state_label.config(text="STATE: ---", fg=self.text_color)
        self.warning_label.config(text="")
        self.video_label.config(image="")
        self.blink_label.config(text="Blinks(60s): 0  |  Rate: 0/min")

    # =====================================================
    def toggle_pause(self):
        self.monitor.toggle_pause()
        if self.monitor.paused:
            self.warning_label.config(text="⏸ PAUSED", fg="#f1c40f")
        else:
            self.warning_label.config(text="")

    # =====================================================
    def exit_app(self):
        from mainscreen import MainScreen  

        def go_main():
            # dừng camera, xóa tất cả widget hiện tại
            self.stop_camera()
            for w in self.root.winfo_children():
                w.destroy()

            # tạo menu chính trên cùng root
            MainScreen(self.root)

        # hiện loading trong lúc chuyển
        show_loading_transition(self.root, "Đang quay về menu chính...", duration=0.5, callback=go_main)


# ============================================================
# MAIN
# ============================================================
if __name__ == "__main__":
    root = tk.Tk()
    app = DriverApp(root)
    root.mainloop()
