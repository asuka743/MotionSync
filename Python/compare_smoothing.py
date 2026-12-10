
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
    / "smoothing_0.20_20261127_113245_204.csv"
)
folder = csv_path.parent

# CSVファイルの読み込み
df = pd.read_csv(csv_path)

valid = df[df["IsTracking"] == 1].copy()

time = valid["Time"].to_numpy()
raw = valid["RawAngle"].to_numpy()

# 比較する平滑化係数
alphas = [1.0, 0.5, 0.2, 0.05]

# 平滑化関数
def smoothing(data, alpha):

    result = np.zeros(len(data))

    result[0] = data[0]

    for i in range(1, len(data)):

        result[i] = (
            (1 - alpha) * result[i - 1]
            + alpha * data[i]
        )

    return result


# 比較結果を保存するリスト
results = []

raw_std = np.std(raw, ddof=1)
raw_diff_std = np.std(np.diff(raw), ddof=1)

# グラフ1：関節角度
plt.figure(figsize=(12, 6))

for alpha in alphas:

    filtered = smoothing(raw, alpha)

    angle_std = np.std(filtered, ddof=1)

    diff_std = np.std(
        np.diff(filtered), ddof=1
    )

    reduction = (
        1 - diff_std / raw_diff_std
    ) * 100

    results.append({
        "Smoothing": alpha,
        "AngleStd": angle_std,
        "AngleChangeStd": diff_std,
        "ReductionPercent": reduction
    })

    plt.plot(
        time,
        filtered,
        label=f"Smoothing = {alpha}",
        alpha=0.8
    )

plt.xlabel("Time [s]")
plt.ylabel("Joint Angle [deg]")
plt.title("Comparison of Smoothing Coefficients")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig(
    folder / "smoothing_comparison.png",
    dpi=300
)

# 統計結果を表に変換
result_df = pd.DataFrame(results)

print("----- Smoothing Comparison -----")
print(result_df.to_string(index=False))

# 比較結果をCSVに保存
result_df.to_csv(
    folder / "smoothing_comparison.csv",
    index=False
)

# グラフ2：角度変化量の標準偏差
plt.figure(figsize=(8, 5))

plt.bar(
    result_df["Smoothing"].astype(str),
    result_df["AngleChangeStd"]
)

plt.xlabel("Smoothing Coefficient")
plt.ylabel("Standard Deviation [deg/frame]")
plt.title("Frame-to-Frame Angle Variation")
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()

plt.savefig(
    folder / "smoothing_std_comparison.png",
    dpi=300
)

plt.show()
