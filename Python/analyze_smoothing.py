
import pandas as pd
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
    / "smoothing_0.20_20261127_113245_204.csv"
)
# グラフの保存先
folder = csv_path.parent

# CSVファイルの読み込み
df = pd.read_csv(csv_path)

# トラッキングが有効なデータを取得
valid = df[df["IsTracking"] == 1].copy()

time = valid["Time"]
raw = valid["RawAngle"]
smoothed = valid["SmoothedAngle"]

# 標準偏差の計算
raw_std = raw.std()
smoothed_std = smoothed.std()

reduction = (1 - smoothed_std / raw_std) * 100

print("----- Smoothing Evaluation -----")
print(f"Samples: {len(valid)}")
print(f"Raw mean: {raw.mean():.3f} deg")
print(f"Smoothed mean: {smoothed.mean():.3f} deg")
print(f"Raw std: {raw_std:.3f} deg")
print(f"Smoothed std: {smoothed_std:.3f} deg")
print(f"Reduction: {reduction:.2f} %")

# フレーム間の角度変化量
raw_diff = raw.diff()
smoothed_diff = smoothed.diff()

raw_diff_std = raw_diff.std()
smoothed_diff_std = smoothed_diff.std()

diff_reduction = (
    1 - smoothed_diff_std / raw_diff_std
) * 100

print(f"Raw change std: {raw_diff_std:.3f} deg")
print(f"Smoothed change std: {smoothed_diff_std:.3f} deg")
print(f"Change reduction: {diff_reduction:.2f} %")

# グラフ1：関節角度の時系列
plt.figure(figsize=(12, 5))

plt.plot(
    time, raw,
    label="Raw Angle",
    alpha=0.5
)

plt.plot(
    time, smoothed,
    label="Smoothed Angle",
    linewidth=1.5
)

plt.xlabel("Time [s]")
plt.ylabel("Joint Angle [deg]")
plt.title("Joint Angle Before and After Smoothing")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig(
    folder / "angle_comparison.png",
    dpi=300
)

# グラフ2：フレーム間の角度変化
plt.figure(figsize=(12, 5))

plt.plot(
    time, raw_diff,
    label="Raw Angle Change",
    alpha=0.5
)

plt.plot(
    time, smoothed_diff,
    label="Smoothed Angle Change",
    linewidth=1.5
)

plt.xlabel("Time [s]")
plt.ylabel("Angle Change [deg/frame]")
plt.title("Frame-to-Frame Angle Change")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig(
    folder / "angle_change_comparison.png",
    dpi=300
)

plt.show()
