
import cv2
import mediapipe as mp
import numpy as np
import socket
import time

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

    # ピース
    if (straight[0] and straight[1]
            and bent[2] and bent[3]):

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


# MediaPipeの設定
mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils

hands = mp_hands.Hands(
    max_num_hands=2,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5
)

# カメラ起動
cap = cv2.VideoCapture(0)

# FPS計測用
fps = 0.0
frame_count = 0
fps_start_time = time.perf_counter()

while True:

    success, img = cap.read()

    if not success:
        break

    imgRGB = cv2.cvtColor(
        img, cv2.COLOR_BGR2RGB
    )

    results = hands.process(imgRGB)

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
        "C: Calibrate visible hands",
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

    cv2.imshow(
        "MotionSync - Both Hands Sender",
        img
    )

    key = cv2.waitKey(1) & 0xFF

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

    # ESCまたはQキーで終了
    if key == 27 or key == ord('q'):
        break


cap.release()
hands.close()
sock.close()
cv2.destroyAllWindows()

