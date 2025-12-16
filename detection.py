import cv2
import numpy as np
import mediapipe as mp
import time
import pygame


# ============================================================
# DRIVER MONITOR (TIÊU CHUẨN QUỐC TẾ) - SỬA LẠI
# ============================================================
class DriverMonitor:
    def __init__(self):

        # ================== INTERNATIONAL STANDARD LIMITS ==================
        self.EAR_THRESH = 0.21
        self.BLINK_DROP = 0.17
        self.MAX_NO_BLINK = 6.0
        self.LOOK_AWAY_TIME = 2.0

        self.GZ_LEFT_MAX = 1.6
        self.GZ_RIGHT_MIN = 0.6

        self.PITCH_UP = -10
        self.PITCH_DOWN = 15
        self.LOOK_UP_TIME = 2.0
        self.LOOK_DOWN_TIME = 2.0

        self.LOOK_SIDE_TIME = 1.5
        self.SIDE_RATIO = 0.8

        self.LEFT_EYE = [33, 160, 158, 133, 153, 144]
        self.RIGHT_EYE = [263, 387, 385, 362, 380, 373]

        # ================== TIMERS ==================
        self.no_blink_time = 0.0
        self.blink_state = 0
        self.lost_time = 0.0

        self.look_up_time = 0.0
        self.look_down_time = 0.0
        self.look_left_time = 0.0
        self.look_right_time = 0.0

        self.prev_time = time.time()

        # ================== PAUSE FEATURE ==================
        self.paused = False

        # ================== LOGGING ==================
        self.LOG_INTERVAL = 3
        self.next_log = time.time() + self.LOG_INTERVAL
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

        # ================== AUDIO (an toàn) ==================
        try:
            pygame.mixer.init()
            self.alarm = pygame.mixer.Sound(
                "preview.mp3"
            )
        except Exception as e:
            print("Warning: pygame init / sound failed:", e)
            self.alarm = None
        self.alarm_on = False

    # -------------------------------------------------------
    # PAUSE TOGGLE (fix indentation)
    # -------------------------------------------------------
    def toggle_pause(self):
        self.paused = not self.paused

        # Reset toàn bộ counter mỗi lần pause hoặc resume
        self.reset_all()

        # Tắt alarm khi pause
        if self.paused:
            self.alarm_off_fn()

    # -------------------------------------------------------
    # RESET ALL TIMERS
    # -------------------------------------------------------
    def reset_all(self):
        self.no_blink_time = 0.0
        self.blink_state = 0
        self.lost_time = 0.0

        self.look_up_time = 0.0
        self.look_down_time = 0.0
        self.look_left_time = 0.0
        self.look_right_time = 0.0

        self.prev_time = time.time()  # tránh dt bị nhảy lớn

    # -------------------------------------------------------
    # LOGGING
    # -------------------------------------------------------
    def _init_log(self):
        try:
            with open(self.log_file, "w", encoding="utf-8") as f:
                f.write("=== SESSION START ===\n")
        except Exception:
            pass

    def write_log(self, message):
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(message + "\n")
        except Exception:
            pass

    def log_state(self, state, lost):
        now = time.time()
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())

        danger_set = {
            "EYES CLOSED", "LOOKING AWAY", "LOOKING DOWN",
            "LOOKING UP", "NO BLINK", "NO FACE",
            "LOOKING LEFT", "LOOKING RIGHT"
        }

        if state in danger_set:
            if now - self.last_danger_log >= self.DANGER_INTERVAL:
                self.write_log(f"[{timestamp}] ⚠ {state} | Lost: {lost:.2f}s (DANGER)")
                self.last_danger_log = now
        else:
            if now >= self.next_log:
                self.write_log(f"[{timestamp}] State: {state} | Lost: {lost:.2f}s")
                self.next_log += self.LOG_INTERVAL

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
    # FEATURE EXTRACTION
    # -------------------------------------------------------
    def EAR(self, lm, idx):
        pts = np.array([lm[i] for i in idx])
        A = np.linalg.norm(pts[1] - pts[5])
        B = np.linalg.norm(pts[2] - pts[4])
        C = np.linalg.norm(pts[0] - pts[3])
        if C == 0:
            return 0.0
        return (A + B) / (2 * C)

    def gaze_ratio(self, lm):
        left_outer, left_inner = lm[33], lm[133]
        right_inner, right_outer = lm[362], lm[263]

        lc = (left_outer + left_inner) / 2
        rc = (right_inner + right_outer) / 2

        hd = np.linalg.norm(rc - lc)
        return 1 if hd == 0 else np.linalg.norm(lc - rc) / hd

    def head_pitch(self, lm, w, h):
        try:
            img_pts = np.array([lm[33], lm[263], lm[1], lm[61], lm[291], lm[199]], dtype="double")
            model_points = np.array([
                [-30, -30, 30], [30, -30, 30], [0, 0, 0],
                [-25, 30, 15], [25, 30, 15], [0, 70, 0],
            ])

            cam = np.array([[w, 0, w/2], [0, w, h/2], [0, 0, 1]])
            retval, rvec, tvec = cv2.solvePnP(model_points, img_pts, cam, np.zeros((4, 1)))
            R, _ = cv2.Rodrigues(rvec)
            return -np.arcsin(R[2][1]) * 180 / np.pi
        except Exception:
            return 0.0

    # -------------------------------------------------------
    # SIDE TURN DETECTION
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
            self.look_left_time = self.look_right_time = 0.0

    # -------------------------------------------------------
    # BLINK STABILITY LOGIC
    # -------------------------------------------------------
    def update_blink(self, EAR_val, dt):
        if EAR_val < self.BLINK_DROP and self.blink_state == 0:
            self.blink_state = 1
        elif self.blink_state == 1 and EAR_val < self.BLINK_DROP:
            self.blink_state = 2
        elif EAR_val > self.BLINK_DROP and self.blink_state == 2:
            self.no_blink_time = 0.0
            self.blink_state = 0
            return
        self.no_blink_time += dt

    # -------------------------------------------------------
    # MAIN LOOP
    # -------------------------------------------------------
    def update(self, frame):

        # ========= PAUSED MODE — SKIP EVERYTHING =========
        if self.paused:
            return "PAUSED", 0.0  # không xử lý gì

        now = time.time()
        dt = now - self.prev_time
        self.prev_time = now

        h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = self.face_mesh.process(rgb)

        state = "OK"

        # ================== NO FACE ==================
        if not result.multi_face_landmarks:
            self.lost_time += dt
            self.reset_head_timers()
            self.no_blink_time = 0.0
            self.blink_state = 0
            state = "NO FACE"
            self.log_state(state, self.lost_time)
            return state, self.lost_time

        lm = [np.array([p.x * w, p.y * h, p.z]) for p in result.multi_face_landmarks[0].landmark]

        EAR_val = (self.EAR(lm, self.LEFT_EYE) + self.EAR(lm, self.RIGHT_EYE)) / 2.0
        self.update_blink(EAR_val, dt)

        gaze = self.gaze_ratio(lm)
        pitch = self.head_pitch(lm, w, h)

        # Head up / down
        self.look_up_time = self.look_up_time + dt if pitch < self.PITCH_UP else 0.0
        self.look_down_time = self.look_down_time + dt if pitch > self.PITCH_DOWN else 0.0

        # Side
        self.detect_side(lm, dt)

        # Reset blink nếu turned side
        if self.look_left_time > self.LOOK_SIDE_TIME or self.look_right_time > self.LOOK_SIDE_TIME:
            self.no_blink_time = 0.0
            self.blink_state = 0

        # Priority states
        if self.look_up_time > self.LOOK_UP_TIME:
            state = "LOOKING UP"
            self.lost_time += dt
        elif self.look_left_time > self.LOOK_SIDE_TIME:
            state = "LOOKING LEFT"
            self.lost_time += dt
        elif self.look_right_time > self.LOOK_SIDE_TIME:
            state = "LOOKING RIGHT"
            self.lost_time += dt
        elif EAR_val < self.EAR_THRESH:
            state = "EYES CLOSED"
            self.lost_time += dt
        elif gaze > self.GZ_LEFT_MAX or gaze < self.GZ_RIGHT_MIN:
            state = "LOOKING AWAY"
            self.lost_time += dt
        elif self.look_down_time > self.LOOK_DOWN_TIME:
            state = "LOOKING DOWN"
            self.lost_time += dt
        elif self.no_blink_time > self.MAX_NO_BLINK:
            state = "NO BLINK"
            self.lost_time += dt
        else:
            state = "OK"
            self.lost_time = 0.0

        self.log_state(state, self.lost_time)

        return state, self.lost_time

    def reset_head_timers(self):
        self.look_up_time = 0.0
        self.look_down_time = 0.0
        self.look_left_time = 0.0
        self.look_right_time = 0.0


# ============================================================
# MAIN LOOP
# ============================================================
if __name__ == "__main__":
    monitor = DriverMonitor()
    cap = cv2.VideoCapture(0)

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        # PHÍM PAUSE (P)
        key = cv2.waitKey(1) & 0xFF
        if key == ord('p'):
            monitor.toggle_pause()

        state, lost = monitor.update(frame)

        # ALARM CONTROL (tự tắt nếu paused)
        if not monitor.paused:
            if lost > monitor.LOOK_AWAY_TIME:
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
            cv2.putText(
                frame, f"STATE: {state}", (30, 60),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0,
                (0, 0, 255) if state != "OK" else (0, 255, 0), 3
            )

            cv2.putText(frame, f"Lost: {lost:.2f}s", (30, 110),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

            cv2.putText(frame, f"NoBlink: {monitor.no_blink_time:.2f}s", (30, 160),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 200, 255), 2)

        cv2.imshow("Driver Monitor AI", frame)

        if key == 27:  # ESC
            break

    monitor.alarm_off_fn()
    cap.release()
    cv2.destroyAllWindows()
