import cv2
import numpy as np
import mediapipe as mp
import time
import pygame
from collections import deque


# ============================================================
# DRIVER MONITOR - SIMPLE CLEAN VERSION (SQUINT-FRIENDLY)
# + BLINK-RATE FATIGUE (17–25 blink/min, THEO TỪNG PHÚT)
# + GIỚI HẠN ALARM CÁC RULE KHÁC TỐI ĐA 20s
# + PHÂN BIỆT EYES CLOSED vs LOOKING DOWN
# + PHÂN BIỆT NHEO vs NHẮM HẲN (CHỈ NHẮM HẲN MỚI +1 BLINK)
# + LOG DANGER TRIGGERED & TIRED TRIGGERED
# ============================================================
class DriverMonitor:
    def __init__(self):

        # ================== THRESHOLDS ==================
        # Mắt mở bình thường ~ 0.25–0.30
        # Nheo mắt ~ 0.18–0.22
        # Nhắm gần như hoàn toàn ~ <= 0.17 (tùy người)
        self.EAR_THRESH = 0.21        # chỉ để tham khảo (không dùng đánh dấu nhắm)
        self.BLINK_DROP = 0.17        # dùng cho logic STARE / EYES CLOSED
        self.MAX_NO_BLINK = 6.0       # Nhìn chằm chằm (không nháy mắt) quá lâu (giây)

        # Ngưỡng NHẮM HẲN để đếm blink (thấp hơn BLINK_DROP 1 chút)
        self.BLINK_FULL_CLOSE = 0.15  # CHỈ khi EAR < ngưỡng này mới tính là nhắm hẳn

        # Cảnh báo nếu ở trạng thái nguy hiểm (mắt nhắm, quay mặt, stare) lâu hơn:
        self.LOOK_AWAY_TIME = 2.0     # giây

        # Quay mặt (dựa trên số landmark 2 bên)
        self.LOOK_SIDE_TIME = 1.5     # giây
        self.SIDE_RATIO = 0.8         # tỉ lệ lệch để coi là quay mặt

        # Landmarks cho mắt (MediaPipe FaceMesh)
        self.LEFT_EYE = [33, 160, 158, 133, 153, 144]
        self.RIGHT_EYE = [263, 387, 385, 362, 380, 373]

        # ---- Landmarks dùng cho nhìn xuống (mí + iris) ----
        # Mí trên / dưới
        self.LEFT_EYE_TOP = 159
        self.LEFT_EYE_BOTTOM = 145
        self.RIGHT_EYE_TOP = 386
        self.RIGHT_EYE_BOTTOM = 374

        # Iris (4 điểm mỗi mắt)
        self.LEFT_IRIS = [468, 469, 470, 471]
        self.RIGHT_IRIS = [473, 474, 475, 476]

        # Ngưỡng tỉ lệ iris gần mí dưới -> coi là nhìn xuống
        self.LOOK_DOWN_RATIO = 0.65
        self.LOOK_DOWN_TIME = 1.5      # nhìn xuống liên tục > 1.5s -> LOOKING DOWN

        # ================== TIMERS ==================
        self.no_blink_time = 0.0
        self.lost_time = 0.0           # thời gian liên tục ở trạng thái DANGER
        self.look_left_time = 0.0
        self.look_right_time = 0.0
        self.look_down_time = 0.0      # thời gian nhìn xuống
        self.prev_time = time.time()

        # =========== GIỚI HẠN ALARM CHO LOST-TIME (20s) ===========
        self.danger_alarm_end = 0.0    # thời điểm dừng kêu tối đa cho 1 “đợt” nguy hiểm

        # ================== BLINK COUNTER ==================
        self.blink_count = 0           # tổng số lần chớp mắt
        self.prev_state = "OK"         # lưu state của frame trước

        # Cờ phục vụ đếm blink dựa trên NHẮM HẲN
        self.eye_closed_for_blink = False  # True khi mắt đang nhắm hẳn (EAR < BLINK_FULL_CLOSE)

        # ===== BLINK RATE (1 PHÚT) & MỆT MỎI =====
        self.BLINK_WINDOW = 60.0       # độ dài 1 "phút" để kiểm tra (giây)
        self.FATIGUE_MIN = 17          # < 17 blink/phút -> mệt mỏi
        self.FATIGUE_MAX = 25          # > 25 blink/phút -> mệt mỏi

        self.blink_times = deque()     # giữ nếu sau này cần
        self.blink_rate = 0.0          # nội bộ: số blink trong phút vừa rồi
        self.fatigue_alarm_end = 0.0   # time đến khi hết kêu còi (do blink-rate)

        self.blink_in_window = 0       # số blink trong block 60s hiện tại
        self.window_start_time = time.time()  # thời điểm bắt đầu block 60s

        # ================== PAUSE FEATURE ==================
        self.paused = False

        # ================== LOGGING ==================
        self.LOG_INTERVAL = 3          # log trạng thái mỗi 3s
        self.next_log = time.time() + self.LOG_INTERVAL

        # dùng cho DANGER_TRIGGERED kiểu cũ, giờ không cần nữa nhưng để nguyên không ảnh hưởng logic
        self.last_danger_log = 0
        self.DANGER_INTERVAL = 3

        self.log_file = "history.txt"
        self._init_log()

        # ================== MEDIAPIPE ==================
        mp_face = mp.solutions.face_mesh
        self.face_mesh = mp_face.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )

        # ================== AUDIO ==================
        try:
            pygame.mixer.init()
            self.alarm = pygame.mixer.Sound("preview.mp3")
        except Exception as e:
            print("Warning: pygame init / sound failed:", e)
            self.alarm = None
        self.alarm_on = False

    # -------------------------------------------------------
    # PAUSE TOGGLE
    # -------------------------------------------------------
    def toggle_pause(self):
        self.paused = not self.paused
        self.reset_all()
        if self.paused:
            self.alarm_off_fn()

    # -------------------------------------------------------
    # RESET
    # -------------------------------------------------------
    def reset_all(self):
        self.no_blink_time = 0.0
        self.lost_time = 0.0
        self.look_left_time = 0.0
        self.look_right_time = 0.0
        self.look_down_time = 0.0
        self.prev_time = time.time()

        self.blink_times.clear()
        self.blink_rate = 0.0
        self.fatigue_alarm_end = 0.0

        self.blink_in_window = 0
        self.window_start_time = time.time()

        self.danger_alarm_end = 0.0

        # reset cờ nhắm hẳn cho blink
        self.eye_closed_for_blink = False

    def reset_side_timers(self):
        self.look_left_time = 0.0
        self.look_right_time = 0.0

    def reset_blink(self):
        self.no_blink_time = 0.0

    # -------------------------------------------------------
    # LOGGING
    # -------------------------------------------------------
    def _init_log(self):
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write("\n=== NEW SESSION START ===\n")
        except Exception:
            pass

    def write_log(self, message):
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(message + "\n")
        except Exception:
            pass

    def log_state(self, state, lost):
        """
        Log định kỳ trạng thái hiện tại theo format thống nhất:
        [time] State: ... | Lost: ...s | NoBlink: ...s | Blinks(60s): N

        Các cảnh báo nguy hiểm / buồn ngủ đã được log riêng:
        - >>> DANGER TRIGGERED | ...
        - >>> TIRED TRIGGERED  | ...
        nên ở đây không dùng '⚠' hay '(DANGER !!!)' nữa.
        """
        now = time.time()
        if now < self.next_log:
            return

        self.next_log = now + self.LOG_INTERVAL
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now))

        self.write_log(
            f"[{timestamp}] State: {state} | "
            f"Lost: {lost:.2f}s | "
            f"NoBlink: {self.no_blink_time:.2f}s | "
            f"Blinks(60s): {self.blink_in_window}"
        )

    # -------------------------------------------------------
    # AUDIO
    # -------------------------------------------------------
    def alarm_on_fn(self):
        if self.alarm is None:
            return
        if not self.alarm_on:
            try:
                self.alarm.play(-1)
                self.alarm_on = True
            except Exception:
                pass

    def alarm_off_fn(self):
        if self.alarm is None:
            return
        if self.alarm_on:
            try:
                self.alarm.stop()
                self.alarm_on = False
            except Exception:
                pass

    # -------------------------------------------------------
    # FATIGUE ALARM STATE (3s)
    # -------------------------------------------------------
    def fatigue_alarm_active(self):
        return time.time() < self.fatigue_alarm_end

    # -------------------------------------------------------
    # FEATURE: EAR
    # -------------------------------------------------------
    def EAR(self, lm, idx):
        pts = np.array([lm[i] for i in idx])
        A = np.linalg.norm(pts[1] - pts[5])
        B = np.linalg.norm(pts[2] - pts[4])
        C = np.linalg.norm(pts[0] - pts[3])
        if C == 0:
            return 0.0
        return (A + B) / (2 * C)

    # -------------------------------------------------------
    # IRIS CENTER Y
    # -------------------------------------------------------
    def iris_center_y(self, lm, iris_idx_list):
        ys = [lm[i][1] for i in iris_idx_list]
        return float(sum(ys) / len(ys))

    # -------------------------------------------------------
    # DETECT LOOKING DOWN (dùng iris + mí trên/dưới)
    # -------------------------------------------------------
    def is_looking_down(self, lm):
        try:
            left_top = lm[self.LEFT_EYE_TOP][1]
            left_bottom = lm[self.LEFT_EYE_BOTTOM][1]
            right_top = lm[self.RIGHT_EYE_TOP][1]
            right_bottom = lm[self.RIGHT_EYE_BOTTOM][1]

            left_center = self.iris_center_y(lm, self.LEFT_IRIS)
            right_center = self.iris_center_y(lm, self.RIGHT_IRIS)
        except IndexError:
            return False

        left_h = left_bottom - left_top
        right_h = right_bottom - right_top
        if left_h <= 0 or right_h <= 0:
            return False

        left_ratio = (left_center - left_top) / left_h
        right_ratio = (right_center - right_top) / right_h
        gaze_ratio = (left_ratio + right_ratio) / 2.0

        return gaze_ratio > self.LOOK_DOWN_RATIO

    # -------------------------------------------------------
    # FEATURE: SIDE TURN
    # -------------------------------------------------------
    def detect_side(self, lm, dt):
        cx = (lm[33][0] + lm[263][0]) / 2
        left = sum(p[0] < cx for p in lm)
        right = sum(p[0] > cx for p in lm)

        if left < self.SIDE_RATIO * right:
            self.look_right_time += dt
            self.look_left_time = 0.0
        elif right < self.SIDE_RATIO * left:
            self.look_left_time += dt
            self.look_right_time = 0.0
        else:
            self.reset_side_timers()

    # -------------------------------------------------------
    # BLINK / STARE LOGIC (RESET WHEN FULLY CLOSED theo BLINK_DROP)
    # -------------------------------------------------------
    def update_blink(self, EAR_val, dt):
        if EAR_val < self.BLINK_DROP:
            self.no_blink_time = 0.0
            return
        self.no_blink_time += dt

    # -------------------------------------------------------
    # UPDATE BLINK RATE & FATIGUE RULE (BLOCK 60s)
    # -------------------------------------------------------
    def update_blink_rate_and_fatigue(self, now):
        elapsed = now - self.window_start_time
        if elapsed >= self.BLINK_WINDOW:
            # Lưu lại số blink trong 60s vừa qua
            blinks_last_min = self.blink_in_window

            # Reset cho block 60s TIẾP THEO trước khi báo
            self.blink_in_window = 0
            self.window_start_time = now

            # Blink rate hiển thị = số blink trong phút vừa rồi
            self.blink_rate = float(blinks_last_min)

            # Kiểm tra rule mệt mỏi với blinks_last_min
            if blinks_last_min < self.FATIGUE_MIN or blinks_last_min > self.FATIGUE_MAX:
                end_time = now + 3.0
                if end_time > self.fatigue_alarm_end:
                    self.fatigue_alarm_end = end_time

                # ===== LOG SỰ KIỆN BUỒN NGỦ (TIRED TRIGGERED) =====
                timestamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now))
                if blinks_last_min < self.FATIGUE_MIN:
                    rate_state = "LOW BLINK RATE"
                else:
                    rate_state = "HIGH BLINK RATE"

                self.write_log(
                    f"[{timestamp}] >>> TIRED TRIGGERED | "
                    f"Blinks(60s): {blinks_last_min} ({rate_state})"
                )

    # -------------------------------------------------------
    # MAIN UPDATE
    # -------------------------------------------------------
    def update(self, frame):

        if self.paused:
            return "PAUSED", 0.0

        now = time.time()
        dt = now - self.prev_time
        self.prev_time = now

        prev_lost = self.lost_time

        h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = self.face_mesh.process(rgb)

        # ================== NO FACE ==================
        if not result.multi_face_landmarks:
            self.lost_time += dt
            self.reset_side_timers()
            self.reset_blink()
            self.look_down_time = 0.0
            self.eye_closed_for_blink = False  # tránh đếm nhầm blink khi mất mặt
            state = "NO FACE"

            if self.lost_time > self.LOOK_AWAY_TIME and prev_lost <= self.LOOK_AWAY_TIME:
                end_time = now + 20.0
                if end_time > self.danger_alarm_end:
                    self.danger_alarm_end = end_time

                # >>> LOG NGAY THỜI ĐIỂM CÒI NGUY HIỂM BẬT (NO FACE) <<<
                timestamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now))
                self.write_log(
                    f"[{timestamp}] >>> DANGER TRIGGERED | "
                    f"State: {state} | Lost: {self.lost_time:.2f}s | "
                    f"NoBlink: {self.no_blink_time:.2f}s"
                )

            self.prev_state = state
            self.log_state(state, self.lost_time)
            return state, self.lost_time

        # ================== CÓ MẶT ==================
        lm = [np.array([p.x * w, p.y * h, p.z])
              for p in result.multi_face_landmarks[0].landmark]

        EAR_val = (self.EAR(lm, self.LEFT_EYE) + self.EAR(lm, self.RIGHT_EYE)) / 2.0

        self.update_blink(EAR_val, dt)
        self.detect_side(lm, dt)

        # NEW: check nhìn xuống
        looking_down = self.is_looking_down(lm)
        if looking_down:
            self.look_down_time += dt
        else:
            self.look_down_time = 0.0

        if self.look_left_time > self.LOOK_SIDE_TIME or self.look_right_time > self.LOOK_SIDE_TIME:
            self.reset_blink()

        # ================== STATE PRIORITY ==================
        if self.look_left_time > self.LOOK_SIDE_TIME:
            state = "LOOKING LEFT"
            self.lost_time += dt

        elif self.look_right_time > self.LOOK_SIDE_TIME:
            state = "LOOKING RIGHT"
            self.lost_time += dt

        elif self.look_down_time > self.LOOK_DOWN_TIME:
            state = "LOOKING DOWN"
            self.lost_time += dt

        elif EAR_val < self.BLINK_DROP and not looking_down:
            # EAR rất thấp, không phải đang nhìn xuống -> nhắm mắt (dùng cho LOST / DANGER)
            state = "EYES CLOSED"
            self.lost_time += dt

        elif self.no_blink_time > self.MAX_NO_BLINK:
            state = "STARE"
            self.lost_time += dt

        else:
            state = "OK"
            self.lost_time = 0.0

        # --- GIỚI HẠN ALARM 20s CHO LOST-TIME ---
        if self.lost_time > self.LOOK_AWAY_TIME and prev_lost <= self.LOOK_AWAY_TIME:
            end_time = now + 20.0
            if end_time > self.danger_alarm_end:
                self.danger_alarm_end = end_time

            # >>> LOG NGAY THỜI ĐIỂM CÒI NGUY HIỂM BẬT (CÓ MẶT) <<<
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now))
            self.write_log(
                f"[{timestamp}] >>> DANGER TRIGGERED | "
                f"State: {state} | Lost: {self.lost_time:.2f}s | "
                f"NoBlink: {self.no_blink_time:.2f}s"
            )

        if state == "OK":
            self.danger_alarm_end = 0.0

        # ================== BLINK COUNTER (NHẮM HẲN) & WINDOW ==================
        # ĐỊNH NGHĨA NHẮM HẲN CHO BLINK: EAR < BLINK_FULL_CLOSE và không nhìn xuống
        fully_closed_for_blink = (EAR_val < self.BLINK_FULL_CLOSE) and (not looking_down)

        # Khi mới chuyển từ "không nhắm hẳn" sang "nhắm hẳn" -> chỉ đánh dấu, CHƯA +1
        if fully_closed_for_blink and not self.eye_closed_for_blink:
            self.eye_closed_for_blink = True

        # Khi mở mắt trở lại sau khi đã NHẮM HẲN -> +1 blink
        elif (not fully_closed_for_blink) and self.eye_closed_for_blink:
            self.blink_count += 1
            self.blink_in_window += 1
            self.eye_closed_for_blink = False

        self.update_blink_rate_and_fatigue(now)
        self.prev_state = state

        self.log_state(state, self.lost_time)
        return state, self.lost_time


# ============================================================
# MAIN LOOP (DEMO CONSOLE)
# ============================================================
if __name__ == "__main__":
    monitor = DriverMonitor()
    cap = cv2.VideoCapture(0)

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        state, lost = monitor.update(frame)

        # ALARM CONTROL
        if not monitor.paused:
            danger_active = (lost > monitor.LOOK_AWAY_TIME) and (time.time() < monitor.danger_alarm_end)
            if danger_active or monitor.fatigue_alarm_active():
                monitor.alarm_on_fn()
            else:
                monitor.alarm_off_fn()
        else:
            monitor.alarm_off_fn()

        # DISPLAY
        if monitor.paused:
            cv2.putText(frame, "PAUSED - Press P to resume", (30, 60),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 255), 3)
        else:
            # ƯU TIÊN HIỂN THỊ: NGUY HIỂM > TIRED > BÌNH THƯỜNG
            danger_active = (lost > monitor.LOOK_AWAY_TIME) and (time.time() < monitor.danger_alarm_end)

            if danger_active:
                disp_state = state
                color = (0, 0, 255) if state != "OK" else (0, 255, 0)

            elif monitor.fatigue_alarm_active():
                disp_state = "TIRED"
                color = (0, 255, 255)  # vàng

            else:
                disp_state = state
                color = (0, 0, 255) if state != "OK" else (0, 255, 0)

            cv2.putText(
                frame, f"STATE: {disp_state}", (30, 60),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0,
                color, 3
            )

            cv2.putText(frame, f"Lost: {lost:.2f}s", (30, 110),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

            cv2.putText(frame, f"NoBlink: {monitor.no_blink_time:.2f}s", (30, 160),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 200, 255), 2)

            cv2.putText(frame, f"Blinks(60s): {monitor.blink_in_window}", (30, 210),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (200, 200, 0), 2)

        cv2.imshow("Driver Monitor AI", frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord('p'):
            monitor.toggle_pause()
        elif key == 27:  # ESC
            break

    monitor.alarm_off_fn()
    cap.release()
    cv2.destroyAllWindows()
