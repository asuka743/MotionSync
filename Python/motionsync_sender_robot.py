
import cv2
import mediapipe as mp
import numpy as np
import socket
import time
import serial

# UDP通信の設定
UDP_IP = "127.0.0.1"

UDP_PORTS = {
    "Right": 5005,
    "Left": 5006
}

sock = socket.socket(
    socket.AF_INET,
    socket.SOCK_DGRAM
)


# =====================================
# ロボット用USBシリアル通信の設定
# =====================================

ROBOT_ENABLED = True
ROBOT_PORT = "COM4"  # Check Arduino IDE port
ROBOT_BAUD_RATE = 115200
ROBOT_SEND_INTERVAL = 0.1

ROBOT_COMMANDS = {
    "STOP",
    "FORWARD",
    "BACKWARD",
    "READY"
}


# 3点から関節角度を計算
def calculate_angle(a, b, c):

    u = a - b
    v = c - b

    length = np.linalg.norm(u) * np.linalg.norm(v)

    if length < 1e-8:
        return None

    cos_theta = np.dot(u, v) / length
    cos_theta = np.clip(cos_theta, -1.0, 1.0)

    return np.degrees(np.arccos(cos_theta))


# ベクトルの正規化
def normalize(v):

    length = np.linalg.norm(v)

    if length < 1e-8:
        return None

    return v / length


# 手のひらの座標系を計算
def calculate_hand_axes(points):

    x_axis = normalize(points[5] - points[17])
    y_temp = normalize(points[9] - points[0])

    if x_axis is None or y_temp is None:
        return None

    z_axis = normalize(np.cross(x_axis, y_temp))

    if z_axis is None:
        return None

    y_axis = normalize(np.cross(z_axis, x_axis))

    if y_axis is None:
        return None

    return x_axis, y_axis, z_axis


# ジェスチャー判別用の閾値
STRAIGHT_THRESHOLD = 25.0
BENT_THRESHOLD = 45.0


def recognize_gesture(bends, points):

    # 4本の指のPIP関節
    index = bends[4]
    middle = bends[7]
    ring = bends[10]
    pinky = bends[13]

    angles = [index, middle, ring, pinky]

    straight = [
        angle <= STRAIGHT_THRESHOLD
        for angle in angles
    ]

    bent = [
        angle >= BENT_THRESHOLD
        for angle in angles
    ]

    # パー
    if all(straight):
        return "OPEN", "STOP"

    # グー
    if all(bent):
        return "FIST", "FORWARD"

    # ピース（専用の判定閾値）
    if (index <= 35
            and middle <= 35
            and ring >= 40
            and pinky >= 40):

        return "PEACE", "BACKWARD"
    # 指差し専用の判定条件
    if (index <= 25
            and middle >= 30
            and ring >= 30
            and pinky >= 30):

        # 人差し指の付け根から指先への方向
        direction = normalize(
            points[8] - points[5]
        )

        if direction is None:
            return "UNKNOWN", "STOP"

        # 操作者から見た左右に変換
        if direction[0] < -0.4:
            return "POINT_RIGHT", "TURN_RIGHT"

        if direction[0] > 0.4:
            return "POINT_LEFT", "TURN_LEFT"

        return "POINTING", "STOP"

    return "UNKNOWN", "STOP"

# 15関節に使用する特徴点
joints = [
    (0, 1, 2),
    (1, 2, 3),
    (2, 3, 4),

    (0, 5, 6),
    (5, 6, 7),
    (6, 7, 8),

    (0, 9, 10),
    (9, 10, 11),
    (10, 11, 12),

    (0, 13, 14),
    (13, 14, 15),
    (14, 15, 16),

    (0, 17, 18),
    (17, 18, 19),
    (18, 19, 20)
]


# 左右それぞれの基準姿勢
baselines = {
    "Right": np.zeros(15),
    "Left": np.zeros(15)
}

baseline_axes = {
    "Right": None,
    "Left": None
}

calibrated = {
    "Right": False,
    "Left": False
}



# 顔認識の設定と関数
# 特徴点番号
# =====================================

RIGHT_EYE = [33, 160, 158, 133, 153, 144]
LEFT_EYE = [362, 385, 387, 263, 373, 380]

MOUTH = [13, 14, 78, 308]

RIGHT_IRIS = 468
LEFT_IRIS = 473

# =====================================
# STEP 60-Aの実測値
# =====================================

RIGHT_EAR_OPEN = 0.303
RIGHT_EAR_CLOSED = 0.172

LEFT_EAR_OPEN = 0.300
LEFT_EAR_CLOSED = 0.156

MAR_CLOSED = 0.031
MAR_OPEN = 0.702

# =====================================
# STEP 60-Bの実測値
# =====================================

GAZE_CENTER_X = 0.495
GAZE_CENTER_Y = 0.4555

# 正面から各方向への変化量
GAZE_LEFT_RANGE = 0.228
GAZE_RIGHT_RANGE = 0.2375
GAZE_UP_RANGE = 0.1385
GAZE_DOWN_RANGE = 0.143

# まばたき時の視線保持閾値
BLINK_THRESHOLD = 0.85

# 左右独立したまばたき感度
RIGHT_BLINK_POWER = 2.0
LEFT_BLINK_POWER = 1.0

# 微小な変動を無視する範囲
RIGHT_BLINK_DEADZONE = 0.15
LEFT_BLINK_DEADZONE = 0.10

# 視線の平滑化係数
GAZE_SMOOTHING = 0.3

# 平滑化後の視線
gaze_x = 0.0
gaze_y = 0.0

# =====================================
# 特徴点からの計算
# =====================================

def distance(a, b):
    return np.linalg.norm(a - b)


def calculate_ear(points, indices):

    p1, p2, p3, p4, p5, p6 = points[indices]

    vertical = (
        distance(p2, p6)
        + distance(p3, p5)
    )

    horizontal = 2 * distance(p1, p4)

    return vertical / max(horizontal, 1e-6)


def calculate_mar(points):

    vertical = distance(points[13], points[14])
    horizontal = distance(points[78], points[308])

    return vertical / max(horizontal, 1e-6)


def calculate_gaze(points, eye_indices, iris_index):

    p1, p2, p3, p4, p5, p6 = points[eye_indices]

    iris = points[iris_index]

    upper = (p2 + p3) / 2
    lower = (p5 + p6) / 2

    horizontal = p4 - p1
    vertical = lower - upper

    x = np.dot(
        iris - p1, horizontal
    ) / max(np.dot(horizontal, horizontal), 1e-6)

    y = np.dot(
        iris - upper, vertical
    ) / max(np.dot(vertical, vertical), 1e-6)

    return x, y


# =====================================
# 表情の正規化
# =====================================

def calculate_blink(ear, open_value, closed_value):

    blink = (
        (open_value - ear)
        / (open_value - closed_value)
    )

    return float(np.clip(blink, 0.0, 1.0))

# まばたき感度の補正
def adjust_blink(blink, power, deadzone):

    # 微小な変動を除去
    blink = np.clip(
        (blink - deadzone) / (1.0 - deadzone),
        0.0,
        1.0
    )

    # 非線形な感度補正
    blink = blink ** power

    return float(blink)

def calculate_mouth_open(mar):

    mouth = (
        (mar - MAR_CLOSED)
        / (MAR_OPEN - MAR_CLOSED)
    )

    return float(np.clip(mouth, 0.0, 1.0))


# =====================================
# 視線の正規化
# =====================================

def normalize_gaze(raw_x, raw_y):

    dx = raw_x - GAZE_CENTER_X
    dy = raw_y - GAZE_CENTER_Y

    # 水平方向
    if dx >= 0:
        x = -dx / GAZE_LEFT_RANGE
    else:
        x = -dx / GAZE_RIGHT_RANGE

    # 垂直方向
    if dy >= 0:
        y = -dy / GAZE_DOWN_RANGE
    else:
        y = -dy / GAZE_UP_RANGE

    return (
        float(np.clip(x, -1.0, 1.0)),
        float(np.clip(y, -1.0, 1.0))
    )

# 統合版: カメラ1台、手と顔を同じフレームから認識
FACE_UDP_PORT = 5007
mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils
mp_face_mesh = mp.solutions.face_mesh


# =====================================
# ロボット用シリアル通信
# =====================================

class RobotSerial:

    def __init__(self):

        self.ser = None
        self.last_send_time = 0.0
        self.last_command = "STOP"
        self.last_response = "---"
        self.receive_buffer = bytearray()
        self.status = "Disabled"
        self.control_state = "STOP"
        self.transition_start = None

    def connect(self):

        if not ROBOT_ENABLED:
            return

        try:
            self.ser = serial.Serial(
                ROBOT_PORT,
                ROBOT_BAUD_RATE,
                timeout=0,
                write_timeout=0.05
            )

            time.sleep(3)
            self.ser.reset_input_buffer()

            self.status = "Connected"

            self.ser.write(b"STOP\n")

            print("Robot serial connected.")

        except (serial.SerialException, OSError) as e:

            print("Robot connection failed:", e)
            self.close()
            self.status = "Connection Error"

    def arm(self, gesture):
        # Only an intentional R key press with a calibrated open palm.
        if self.ser is None or gesture != "OPEN" or self.control_state in ("FORWARD", "BACKWARD"):
            return
        try:
            self.ser.write(b"ARM\n")
            self.control_state = "READY"
            self.transition_start = None
            self.last_send_time = 0.0
        except (serial.SerialException, OSError):
            self.close()
            self.status = "Communication Error"

    
    def gate(self, gesture, command):

        # 接続できていない場合は停止
        if self.ser is None:
            self.control_state = "STOP"
            self.transition_start = None
            return "STOP"

        # 手を見失った場合は即座に停止
        if gesture == "NO HAND":
            self.control_state = "STOP"
            self.transition_start = None
            return "STOP"

        # 操作許可中
        if self.control_state == "READY":

            if gesture == "OPEN":
                self.transition_start = None
                return "READY"

            # 前進・後進が確定
            if command in ("FORWARD", "BACKWARD"):
                self.transition_start = None
                self.control_state = command
                return command

            # 指を曲げている途中の判定不能
            if gesture == "UNKNOWN":

                now = time.monotonic()

                if self.transition_start is None:
                    self.transition_start = now

                # 最大0.8秒だけ待機状態を維持
                # この間、ロボットは動かさない
                if now - self.transition_start < 0.8:
                    return "READY"

        # 歩行中
        elif self.control_state in ("FORWARD", "BACKWARD"):

            if command == self.control_state:
                return command

        # その他は停止・操作許可解除
        if self.control_state != "STOP":
            print(
                f"STOP reason: "
                f"state={self.control_state}, "c
                f"gesture={gesture}, "
                f"command={command}"
            )

        self.control_state = "STOP"
        self.transition_start = None

        return "STOP"


    def emergency_stop(self):
        self.control_state = "STOP"
        self.last_send_time = 0.0
        self.update("STOP")

    def update(self, command):

        if self.ser is None:
            return

        if command not in ROBOT_COMMANDS:
            command = "STOP"

        try:
            now = time.monotonic()

            # 周期的に送信する
            # コマンドが変わった場合は即座に送信
            if (
                now - self.last_send_time
                >= ROBOT_SEND_INTERVAL
                or command != self.last_command
            ):

                message = command + "\n"

                self.ser.write(
                    message.encode("utf-8")
                )

                self.last_send_time = now
                self.last_command = command

            # 返信を待たずに受信済みデータだけ取得
            waiting = self.ser.in_waiting

            if waiting > 0:

                self.receive_buffer.extend(
                    self.ser.read(waiting)
                )

            # 改行単位で返信を取り出す
            while b"\n" in self.receive_buffer:

                line, _, remaining = (
                    self.receive_buffer.partition(b"\n")
                )

                self.receive_buffer = remaining

                response = line.decode(
                    "utf-8",
                    errors="replace"
                ).strip()

                if response:

                    if response != self.last_response:
                        print("Robot RX:", response)

                    self.last_response = response

            # 異常に長い受信データへの対策
            if len(self.receive_buffer) > 4096:
                self.receive_buffer.clear()

        except (serial.SerialException, OSError) as e:

            print("Robot serial error:", e)
            self.close()
            self.status = "Communication Error"

    def close(self):

        if self.ser is not None:

            try:
                self.ser.write(b"STOP\n")

            except (serial.SerialException, OSError):
                pass

            finally:
                try:
                    self.ser.close()
                except (serial.SerialException, OSError):
                    pass

                self.ser = None

        self.control_state = "STOP"
        self.status = "Disconnected"


def main():
    global gaze_x, gaze_y, GAZE_CENTER_X, GAZE_CENTER_Y
    
    robot = RobotSerial()

    cap = cv2.VideoCapture(0)
    try:
        if not cap.isOpened():
            raise RuntimeError("Camera could not be opened.")
        robot.connect()

        with mp_hands.Hands(max_num_hands=2, min_detection_confidence=0.5,
                            min_tracking_confidence=0.5) as hands, \
             mp_face_mesh.FaceMesh(max_num_faces=1, refine_landmarks=True,
                                   min_detection_confidence=0.5,
                                   min_tracking_confidence=0.5) as face_mesh:
            fps = 0.0
            frame_count = 0
            fps_start_time = time.perf_counter()
            while True:
                success, img = cap.read()
                if not success:
                    break
                frame = img.copy()
                height, width = frame.shape[:2]
                imgRGB = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                results = hands.process(imgRGB)
                face_results = face_mesh.process(imgRGB)
                face_detected = False
                gaze_valid = False

                if face_results.multi_face_landmarks:

                    face_detected = True

                    face = face_results.multi_face_landmarks[0]

                    points = np.array([
                        [p.x * width, p.y * height]
                        for p in face.landmark
                    ])

                    # -------------------------
                    # EAR / MAR
                    # -------------------------

                    right_ear = calculate_ear(
                        points, RIGHT_EYE
                    )

                    left_ear = calculate_ear(
                        points, LEFT_EYE
                    )

                    mar = calculate_mar(points)

                    # -------------------------
                    # 表情の正規化
                    # -------------------------

                    right_blink = calculate_blink(
                        right_ear,
                        RIGHT_EAR_OPEN,
                        RIGHT_EAR_CLOSED
                    )

                    left_blink = calculate_blink(
                        left_ear,
                        LEFT_EAR_OPEN,
                        LEFT_EAR_CLOSED
                    )

                    mouth_open = calculate_mouth_open(mar)

                    # 左右独立したまばたき感度補正
                    right_blink = adjust_blink(
                        right_blink,
                        RIGHT_BLINK_POWER,
                        RIGHT_BLINK_DEADZONE
                    )  

                    left_blink =    adjust_blink(
                        left_blink,
                        LEFT_BLINK_POWER,
                        LEFT_BLINK_DEADZONE
                    )

                    # -------------------------
                    # 視線の計算
                    # -------------------------

                    right_x, right_y = calculate_gaze(
                        points, RIGHT_EYE, RIGHT_IRIS
                    )

                    left_x, left_y = calculate_gaze(
                        points, LEFT_EYE, LEFT_IRIS
                    )

                    raw_gaze_x = (right_x + left_x) / 2
                    raw_gaze_y = (right_y + left_y) / 2

                    right_eye_valid = right_blink < BLINK_THRESHOLD
                    left_eye_valid = left_blink < BLINK_THRESHOLD

                    # 開いている目の視線情報だけを利用
                    if right_eye_valid and left_eye_valid:

                        raw_gaze_x = (right_x + left_x) / 2
                        raw_gaze_y = (right_y + left_y) / 2

                    elif right_eye_valid:

                        raw_gaze_x = right_x
                        raw_gaze_y = right_y

                    elif left_eye_valid:

                        raw_gaze_x = left_x
                        raw_gaze_y = left_y

                    # 少なくとも片目が開いていれば更新
                    gaze_valid = right_eye_valid or left_eye_valid

                    if gaze_valid:

                        target_x, target_y = normalize_gaze(
                            raw_gaze_x,
                            raw_gaze_y
                        )

                        # 指の制御と同様の平滑化
                        gaze_x += GAZE_SMOOTHING * (
                            target_x - gaze_x
                        )

                        gaze_y += GAZE_SMOOTHING * (
                            target_y - gaze_y
                        )

                    # -------------------------
                    # 特徴点の描画
                    # -------------------------

                    indices = (
                        RIGHT_EYE
                        + LEFT_EYE
                        + MOUTH
                        + list(range(468, 478))
                    )

                    for index in indices:

                        x, y = points[index].astype(int)

                        color = (
                            (255, 255, 0)
                            if index >= 468
                            else (0, 255, 0)
                        )

                        cv2.circle(
                            frame, (x, y),
                            3, color, -1
                        )

                    # -------------------------
                    # 数値の表示
                    # -------------------------

                    texts = [
                        f"Right Blink: {right_blink:.3f}",
                        f"Left Blink: {left_blink:.3f}",
                        f"Mouth Open: {mouth_open:.3f}",
                        f"Gaze X: {gaze_x:+.3f}",
                        f"Gaze Y: {gaze_y:+.3f}",
                        "Gaze: Tracking" if gaze_valid
                        else "Gaze: Hold (Blink)",
                        "V: Calibrate gaze / Q: Quit"
                    ]

                    for i, text in enumerate(texts):

                        cv2.putText(
                            frame, text,
                            (15, 25 + i * 25),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.6,
                            (0, 255, 0),
                            2
                        )

                    # -------------------------
                    # 視線の可視化
                    # -------------------------

                    size = min(120, width - 20, height - 20)

                    if size > 20:

                        cx = width - size // 2 - 15
                        cy = height - size // 2 - 15

                        radius = size // 2 - 5

                        cv2.rectangle(
                            frame,
                            (cx - radius, cy - radius),
                            (cx + radius, cy + radius),
                            (255, 255, 255),
                            1
                        )

                        cv2.line(
                            frame,
                            (cx - radius, cy),
                            (cx + radius, cy),
                            (180, 180, 180), 1
                        )

                        cv2.line(
                            frame,
                            (cx, cy - radius),
                            (cx, cy + radius),
                            (180, 180, 180), 1
                        )

                        gx = int(cx + gaze_x * radius)
                        gy = int(cy - gaze_y * radius)

                        cv2.circle(
                            frame,
                            (gx, gy),
                            6,
                            (0, 255, 0),
                            -1
                        )

                else:

                    # 認識消失時は初期値へ戻す
                    right_blink = 0.0
                    left_blink = 0.0
                    mouth_open = 0.0
                    gaze_x = 0.0
                    gaze_y = 0.0

                    cv2.putText(
                        frame,
                        "Face Not Detected",
                        (20, 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 0, 255),
                        2
                    )

                # UDP通信で表情・視線データを送信
                data = [
                    right_blink,
                    left_blink,
                    mouth_open,
                    gaze_x,
                    gaze_y
                ]

                message = ",".join(
                    f"{value:.4f}" for value in data
                )

                sock.sendto(
                    message.encode("utf-8"),
                    (UDP_IP, FACE_UDP_PORT)
                )


                # 現在のフレームの左右のデータ
                current_bends = {
                    "Right": None,
                    "Left": None
                }

                current_axes = {
                    "Right": None,
                    "Left": None
                }

                # ジェスチャー情報
                gesture = "NO HAND"
                command = "STOP"

                right_points = None

                if (results.multi_hand_landmarks
                        and results.multi_hand_world_landmarks
                        and results.multi_handedness):

                    for handLms, worldLms, handedness in zip(
                        results.multi_hand_landmarks,
                        results.multi_hand_world_landmarks,
                        results.multi_handedness
                    ):

                        # 左右の判別
                        classification = handedness.classification[0]
                        label = classification.label
                        score = classification.score

                        # 非ミラー映像なので左右を反転
                        if label == "Left":
                            label = "Right"
                        else:
                            label = "Left"

                        # 確信度が低い場合は使用しない
                        if score < 0.7:
                            continue

                        # 特徴点の描画
                        mp_draw.draw_landmarks(
                            img,
                            handLms,
                            mp_hands.HAND_CONNECTIONS
                        )

                        # 21点の3次元座標
                        points = np.array([
                            [lm.x, lm.y, lm.z]
                            for lm in worldLms.landmark
                        ])

                        axes = calculate_hand_axes(points)

                        raw_bends = []

                        # 15関節の角度を計算
                        for a, b, c in joints:

                            angle = calculate_angle(
                                points[a],
                                points[b],
                                points[c]
                            )

                            if angle is None:
                                break

                            raw_bends.append(180 - angle)

                        if len(raw_bends) != 15:
                            continue

                        if axes is None:
                            continue

                        # 同じ左右ラベルが重複した場合は
                        # その手のデータを無効にする
                        if current_bends[label] is not None:
                            current_bends[label] = None
                            current_axes[label] = None
                            continue

                        # 左右別に現在のデータを保存
                        current_bends[label] = np.array(raw_bends)
                        current_axes[label] = axes

                        # ジェスチャー認識用に右手の座標を保存
                        if label == "Right":

                            h, w = img.shape[:2]

                            right_points = np.array([
                                [lm.x * w, lm.y * h]
                                for lm in handLms.landmark
                        ])

                        # 手首付近に左右の名前を表示
                        h, w, _ = img.shape

                        wrist = handLms.landmark[0]

                        x = int(wrist.x * w)
                        y = int(wrist.y * h)

                        color = (
                            (0, 255, 0)
                            if label == "Right"
                            else (255, 180, 0)
                        )

                        cv2.putText(
                            img,
                            f"{label} {score:.2f}",
                            (x, max(25, y - 15)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.7,
                            color,
                            2
                        )

                # 右手のジェスチャーを判別
                if (calibrated["Right"]
                        and current_bends["Right"] is not None
                        and right_points is not None):

                    right_bends = np.clip(
                        current_bends["Right"]
                        - baselines["Right"],
                        0, 110
                    )

                    gesture, command = recognize_gesture(
                        right_bends,
                        right_points
                    )

                    # デバッグ用の関節角度表示
                    cv2.putText(
                        img,
                        f"I:{right_bends[4]:.1f} "
                        f"M:{right_bends[7]:.1f} "
                        f"R:{right_bends[10]:.1f} "
                        f"P:{right_bends[13]:.1f}",
                        (10, 220),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (255, 255, 255),
                        2
                    )

                # Arduino Uno: explicit arm, only forward/backward/stop
                command = robot.gate(gesture, command)
                robot.update(command)

                # 左右それぞれのデータを送信
                for label in ["Right", "Left"]:

                    if (calibrated[label]
                            and current_bends[label] is not None
                            and current_axes[label] is not None
                            and baseline_axes[label] is not None):

                        # 基準姿勢との差を計算
                        bends = (
                            current_bends[label]
                            - baselines[label]
                        )

                        bends = np.clip(bends, 0, 110)

                        x, y, z = current_axes[label]
                        bx, by, bz = baseline_axes[label]

                        # 合計27個のデータ
                        data = np.concatenate([
                            bends,
                            y, z,
                            by, bz
                        ])

                        message = ",".join(
                            f"{value:.5f}" for value in data
                        )

                        # 左右別のポートへ送信
                        sock.sendto(
                            message.encode("utf-8"),
                            (UDP_IP, UDP_PORTS[label])
                        )

                # 左右の認識・校正状態を表示
                for i, label in enumerate(["Right", "Left"]):

                    detected = current_bends[label] is not None

                    if not detected:
                        status = "Lost"
                        color = (0, 0, 255)

                    elif calibrated[label]:
                        status = "Calibrated / Sending"
                        color = (0, 255, 0)

                    else:
                        status = "Not calibrated"
                        color = (0, 255, 255)

                    cv2.putText(
                        img,
                        f"{label}: {status}",
                        (10, 30 + i * 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        color,
                        2
                    )

                cv2.putText(
                    img,
                    "C: Hands / V: Gaze / R: Arm",
                    (10, 100),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    2
                )

                # FPSの計算
                frame_count += 1

                current_time = time.perf_counter()
                elapsed = current_time - fps_start_time

                if elapsed >= 1.0:

                    fps = frame_count / elapsed

                    frame_count = 0
                    fps_start_time = current_time

                # FPSの表示
                cv2.putText(
                    img,
                    f"FPS: {fps:.1f}",
                    (10, 130),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (255, 255, 255),
                    2
                )

                # ジェスチャーの表示
                cv2.putText(
                    img,
                    f"Gesture: {gesture}",
                    (10, 160),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (255, 255, 255),
                    2
                )

                # 操作指令の表示色
                command_color = (
                    (0, 0, 255)
                    if command == "STOP"
                    else (0, 255, 0)
                )

                cv2.putText(
                    img,
                    f"Command: {command}",
                    (10, 190),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    command_color,
                    2
                )


                # ロボットの通信ポート状態
                robot_color = (
                    (0, 255, 0)
                    if robot.status == "Connected"
                    else (0, 0, 255)
                )

                cv2.putText(
                    img,
                    f"Robot: {robot.status}",
                    (10, 250),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    robot_color,
                    2
                )

                # Arduino Unoからの最新の返信
                cv2.putText(
                    img,
                    f"RX: {robot.last_response}",
                    (10, 280),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    2
                )


                # 同じフレームの手・顔の結果を別パネルで表示
                cv2.imshow("MotionSync - Hands and Face", np.hstack((img, frame)))
                key = cv2.waitKey(1) & 0xFF
                if key == ord("r"):
                    robot.arm(gesture)
                if key == ord(" ") or key == ord("c"):
                    robot.emergency_stop()
                # Cキーで認識中の手をキャリブレーション
                if key == ord('c'):

                    for label in ["Right", "Left"]:

                        if (current_bends[label] is not None
                                and current_axes[label] is not None):

                            baselines[label] = (
                                current_bends[label].copy()
                            )

                            baseline_axes[label] = tuple(
                                axis.copy()
                                for axis in current_axes[label]
                            )

                            calibrated[label] = True

                            print(
                                f"{label}: Calibration completed"
                            )

                # 正面の視線をキャリブレーション
                if key == ord("v"):

                    if face_detected and right_eye_valid and left_eye_valid:

                        GAZE_CENTER_X = raw_gaze_x
                        GAZE_CENTER_Y = raw_gaze_y

                        gaze_x = 0.0
                        gaze_y = 0.0

                        print("Gaze calibration completed.")
                        print(
                            f"Center X: {GAZE_CENTER_X:.3f}"
                        )
                        print(
                            f"Center Y: {GAZE_CENTER_Y:.3f}"
                        )

                    else:
                        print("Open both eyes and try again.")


                if key == 27 or key == ord('q'):
                    break

    finally:
        robot.close()
        cap.release()
        sock.close()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
