
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

# プロジェクトのルートフォルダ
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# CSVファイルの保存場所
csv_path = (
    PROJECT_ROOT
    / "Documents"
    / "Experiments"
    / "Smooting"
    / "smoothing_0.20_20261127_120005_340.csv"
)

folder = csv_path.parent

df = pd.read_csv(csv_path)

time = df["Time"].to_numpy()
raw = df["RawAngle"].to_numpy()
smoothed = df["SmoothedAngle"].to_numpy()

# トラッキング状態の確認
if not (df["IsTracking"] == 1).all():
    raise ValueError("Tracking was interrupted.")

# 判定基準の角度
threshold = 35.0

# 基準角度を通過した時刻を取得する関数
def find_crossings(data):

    above = data >= threshold

    rising = np.where(
        (~above[:-1]) & above[1:]
    )[0] + 1

    falling = np.where(
        above[:-1] & (~above[1:])
    )[0] + 1

    return time[rising], time[falling]


# 平滑化前後の通過時刻
raw_rise, raw_fall = find_crossings(raw)

smooth_rise, smooth_fall = find_crossings(
    smoothed
)

# 通過回数の確認
if (len(raw_rise) != len(smooth_rise)
        or len(raw_fall) != len(smooth_fall)):
    raise ValueError("Crossing counts do not match.")

# 応答遅れをミリ秒に変換
rise_delay = (smooth_rise - raw_rise) * 1000

fall_delay = (smooth_fall - raw_fall) * 1000

all_delay = np.concatenate([
    rise_delay, fall_delay
])

print("----- Response Evaluation -----")

print("Closing delay [ms]:", rise_delay)
print("Opening delay [ms]:", fall_delay)

print(f"Mean delay: {all_delay.mean():.2f} ms")
print(f"Min delay: {all_delay.min():.2f} ms")
print(f"Max delay: {all_delay.max():.2f} ms")

# グラフ1：関節角度の時系列
plt.figure(figsize=(12, 5))

plt.plot(
    time, raw,
    label="Raw Angle",
    alpha=0.6
)

plt.plot(
    time, smoothed,
    label="Smoothed Angle"
)

plt.axhline(
    threshold,
    linestyle="--",
    label="Threshold"
)

plt.xlabel("Time [s]")
plt.ylabel("Joint Angle [deg]")
plt.title("Dynamic Motion Response")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig(
    folder / "dynamic_response.png",
    dpi=300
)

# グラフ2：応答遅れ
plt.figure(figsize=(8, 5))

labels = [
    f"Close {i + 1}"
    for i in range(len(rise_delay))
] + [
    f"Open {i + 1}"
    for i in range(len(fall_delay))
]

plt.bar(labels, all_delay)

plt.axhline(
    all_delay.mean(),
    linestyle="--",
    label="Mean Delay"
)

plt.ylabel("Delay [ms]")
plt.title("Smoothing Response Delay")
plt.legend()
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()

plt.savefig(
    folder / "response_delay.png",
    dpi=300
)

plt.show()
