import socket
import cv2
import mediapipe as mp
import numpy as np

mp_face_mesh = mp.solutions.face_mesh

# UDP通信設定
UDP_IP = "127.0.0.1"
UDP_PORT = 5007

sock = socket.socket(
    socket.AF_INET,
    socket.SOCK_DGRAM
)

# =====================================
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


# =====================================
# カメラ
# =====================================

cap = cv2.VideoCapture(0)

if not cap.isOpened():
    raise RuntimeError("Camera could not be opened.")

with mp_face_mesh.FaceMesh(
    max_num_faces=1,
    refine_landmarks=True,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5
) as face_mesh:

    while cap.isOpened():

        success, frame = cap.read()

        if not success:
            break

        height, width = frame.shape[:2]

        rgb = cv2.cvtColor(
            frame, cv2.COLOR_BGR2RGB
        )

        results = face_mesh.process(rgb)

        face_detected = False
        gaze_valid = False

        if results.multi_face_landmarks:

            face_detected = True

            face = results.multi_face_landmarks[0]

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
                "C: Calibrate / Q: Quit"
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
            (UDP_IP, UDP_PORT)
        )

        cv2.imshow(
            "MotionSync - Face Calibration Test",
            frame
        )

        key = cv2.waitKey(1) & 0xFF

        # 正面の視線をキャリブレーション
        if key == ord("c"):

            if face_detected and gaze_valid:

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

        if key == ord("q") or key == 27:
            break

cap.release()
sock.close()
cv2.destroyAllWindows()
