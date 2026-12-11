
# MotionSync

Webカメラを利用したリアルタイムモーショントラッキングシステム

## 作品概要 / Overview

MotionSyncは、Webカメラ1台を用いて両手・表情・視線を認識し、
Unity上の3Dアバターにリアルタイムで反映するシステムです。

MediaPipeによる特徴点推定、Pythonによる関節角度・姿勢計算、
UDP通信、Unityによるアバター制御を組み合わせています。

モーションキャプチャー専用機器を使用せず、
身近な機材でキャラクターの動きを再現することを目的としています。

https://youtu.be/0C368ZXa5lw

## 制作動機 / Motivation

アニメや漫画などの創作世界への憧れを原点に、アバターを通して自分の動きや個性を表現できる技術に関心を持ち、制作を開始しました。大学で学んだ工学的な知識を活かし、身近なWebカメラでバーチャル表現を楽しめる可能性を探っています。自作キャラクターが自分の動きに連動する体験を通して、モーションキャプチャーの基礎技術を学びました。

## 主な機能 / Features

### Hand Tracking

- 左右の手の独立したトラッキング
- 両手30関節の角度制御
- 手首・前腕の回転制御
- 関節角度の平滑化
- 基準姿勢のキャリブレーション
- 認識消失時の初期姿勢への復帰

### Facial Tracking

- 左右独立したまばたき制御
- 口の開閉制御
- 上下左右の視線追従
- 左右独立したまばたき感度補正
- デッドゾーンによる微小変動の抑制
- 開眼状態に応じた視線情報の選択

### User Interface

- 左右の手の認識状態表示
- 関節角度のリアルタイム表示
- 平滑化係数の調整
- 手首・前腕への回転分担率の調整
- パラメータのリセット機能

### Robot Application

右手のジェスチャーからロボット操作指令を生成する機能を実装。

- STOP
- FORWARD
- BACKWARD
- TURN_LEFT
- TURN_RIGHT

| 右手のジェスチャー | 指令 |
|---|---|
| パー | STOP |
| グー | FORWARD |
| ピース | BACKWARD |
| 左方向を指す | TURN_LEFT |
| 右方向を指す | TURN_RIGHT |

- pyserialによるUSBシリアル通信（115200 baud、LF区切り）を追加。
- ESP32で5種類の指令の受信・ACK返信、500msの通信タイムアウトによるSTOPへの状態遷移を検証済み。
- 指令は原則100ms間隔または変更時に送信。右手の認識消失・未校正・未定義ジェスチャーではSTOPを送信する設計。
- シリアル接続失敗や切断時も、Unityへのトラッキング送信を継続できることを確認。

四足歩行ロボットは国際PBLの共同制作機体を利用した応用実験です。ESP32の書き込み不調を受けてArduino Unoへ移行し、PCA9685による8サーボの個別調整と前進・後進の歩行シーケンスを試作しました。シリアルモニタから各サーボのパルス幅、歩幅、上下動作量、速度を変更できます。

**2026年12月10日時点:** CH3・CH14の動作不良が残っており、交換・再調整予定です。地上での安定歩行、Arduino UnoでのMotionSyncとの統合および物理的な停止性能は未検証です。通信試験のSTOPは論理状態の確認であり、実機の安全停止を保証するものではありません。

## システム構成 / System Architecture

```text
Web Camera
    |
    v
Python / MediaPipe
    |
    |-- Hands: 左右各21特徴点
    |-- Face Mesh: 478特徴点
    |
    v
UDP Communication
    |
    |-- Port 5005: Right Hand (27 values)
    |-- Port 5006: Left Hand (27 values)
    |-- Port 5007: Face (5 values)
    |
    v
Unity / UniVRM
    |
    v
3D Avatar Motion

Python / Gesture Recognition
    |
    v
USB Serial (115200 baud)
    |
    v
ESP32 Receiver (ACK / timeout: tested)

Arduino Uno + PCA9685 + 8 servos
    (walking prototype; integration pending)
```

## 開発環境 / Development Environment

- OS: Windows
- Unity: 2022.3.25f1
- Python: 3.12.10
- MediaPipe: 0.10.21
- OpenCV contrib: 4.11.0.86
- NumPy: 1.26.4
- UniVRM: 0.128.0
- VRoid Studio
- Visual Studio Code
- pyserial（ロボット通信、バージョンは実行環境で確認）
- Arduino IDE / Adafruit PWM Servo Driver Library（ロボット試作）

## セットアップ / Setup

### 1. Python環境の構築

Python 3.12を使用してください。

Windows PowerShellでプロジェクトのルートフォルダを開き、
以下のコマンドを実行します。

```powershell
py -3.12 -m venv "$env:USERPROFILE\venvs\motionsync_verify"

& "$env:USERPROFILE\venvs\motionsync_verify\Scripts\python.exe" -m pip install -r .\Python\requirements.txt
```

依存ライブラリの整合性を確認します。

```powershell
& "$env:USERPROFILE\venvs\motionsync_verify\Scripts\python.exe" -m pip check
```

日本語を含むパスによるMediaPipeの読み込み問題を避けるため、
仮想環境はプロジェクト外のパスに作成しています。

ロボット通信版ではpyserialが必要です。依存一覧に未記載の場合は以下で追加し、pip checkを再実行してください。

```powershell
& "$env:USERPROFILE\venvs\motionsync_verify\Scripts\python.exe" -m pip install pyserial
```

### 2. Unityプロジェクトの起動

1. Unity HubからMotionSyncプロジェクトを開く。
2. Assets/Scenes/AvatarFaceTrackingDemo.unityを開く。
3. UnityのPlayボタンを押す。

### 3. Pythonプログラムの起動

アバター単体のデモでは、通信統合版の `motionsync_sender.py` 内で `ROBOT_ENABLED = False` に設定してください。実機の誤動作を防ぐため、ロボット用電源は接続しない状態で起動してください。

ESP32の通信試験を再現する場合は、対応する通信受信スケッチを使用し、`ROBOT_PORT` を実際のCOM番号に合わせます（検証時はCOM3）。Arduino UnoではCOM4を確認しましたが、歩行試作スケッチは通信受信版と互換ではないため、そのまま連携させないでください。Arduino IDEのシリアルモニタはPython通信時に閉じます。

```powershell
& "$env:USERPROFILE\venvs\motionsync_verify\Scripts\python.exe" .\Python\motionsync_sender.py
```

Webカメラの映像が表示されると、
トラッキングが開始されます。

## 操作方法 / Controls

| Key | Function |
|---|---|
| C | 両手の基準姿勢を登録 |
| V | 正面の視線位置を登録 |
| Q | Pythonプログラムを終了 |

両手を開いた状態でCキーを押し、
カメラのレンズを見ながらVキーを押してください。

## 技術的な工夫 / Technical Improvements

### 関節角度の計算

手の3次元特徴点からベクトルを生成し、
内積を用いて指の関節角度を計算しています。

### 平滑化処理

指数移動平均を用いて関節角度の微小な変動を抑制し、
動作の滑らかさと応答性の両立を図りました。

### 手首・前腕の回転制御

手首の回転を前腕にも分担させることで、
手の裏返し時に発生する不自然なねじれを軽減しました。

### 表情・視線制御

EAR、MAR、虹彩中心の相対位置を利用して、
まばたき、口の開閉、視線方向を推定しています。

左右独立した非線形感度補正とデッドゾーンを導入し、
まぶたの微小な変動を抑制しました。

また、開眼状態に応じて利用する目の視線情報を選択し、
下方向を見た際の視線追従停止を改善しました。

## 性能評価 / Performance

### 関節角度の平滑化

- 平滑化係数: 0.20
- フレーム間角度変化の標準偏差: 約68.4%低減
- 平滑化による平均応答遅延: 約25.5 ms

右手人差し指PIP関節を対象とし、標準偏差の低減率は同一入力記録のオフライン比較、応答遅延は別の開閉動作実験による結果です。
システム全体の遅延や認識精度を示すものではありません。

### 統合版のFPS測定

| 認識対象 | Python FPS | Unity FPS |
|---|---:|---:|
| 認識なし | 22.0 | 105 |
| 顔のみ | 20.5 | 98 |
| 右手のみ | 12.8 | 108 |
| 両手のみ | 12.9 | 110 |
| 右手＋顔 | 12.0 | 99 |
| 両手＋顔 | 12.2 | 101 |

開発環境における簡易測定値です。

Python側の認識処理速度とUnity側の描画速度は
異なる指標として測定しています。

## キャラクターデザイン / Character Design

自身のオリジナルキャラクターのイラストをもとに、
VRoid Studioを使用して3Dアバターを制作しました。

VRM形式でUnityに導入し、
ボーン設定・初期姿勢・マテリアルなどを調整しています。

## 現在の制約 / Limitations

- 指の外転・内転および親指の対立運動の再現
- 手や顔の遮蔽による認識精度の低下
- 顔の向きによる視線推定への影響
- Python側の認識処理速度
- 頭部・上半身のトラッキングは未実装
- ロボットの通信検証はESP32で実施済み。Arduino Unoでの統合・安定歩行・安全停止は未検証
- 認識復帰時の自動再始動を防ぐ仕組み、通信再接続処理は今後の課題

## 今後の展望 / Future Work

- 認識処理の高速化
- モーションの自然さの向上
- 頭部・上半身トラッキングへの拡張
- Arduino Unoによる実機歩行の検証と通信統合
- 演者の表現を支える調整UIの発展、現実の装置と連動する演出の検討（応用構想）

## 開発記録 / Development Log

開発過程、技術的な課題、改善方法、実験結果については
Documents/DevelopmentLog.mdに記録しています。

## AIの活用 / AI Assistance

本プロジェクトでは、生成AIをPython・C#・Arduino C++のコード生成支援、
技術学習、エラーの原因調査、改善方法の検討に活用しました。

実機での動作確認、問題の発見、パラメータ調整、
比較実験、Unity上でのモデル設定および
キャラクターデザインなどに自身で取り組みました。すべてのコードを独力で記述したものではありません。

## 制作情報 / Project Information

- 制作形態: 個人開発
- 制作年: 2026年
- 使用言語: Python, C#, Arduino C++
- ロボット機体: 国際PBLの共同制作（MotionSync本体は個人制作）
- 最終更新: 2026年12月10日


## 外部ライブラリ・使用ツール / Third-Party Libraries

- UniVRM / UniGLTF v0.128.0
  https://github.com/vrm-c/UniVRM
- MediaPipe
- OpenCV
- NumPy
- protobuf
- Matplotlib
- pandas
- pyserial
- Adafruit PWM Servo Driver Library

各外部ライブラリの著作権およびライセンスは、
それぞれの権利者に帰属します。
同梱する外部ライブラリのライセンス表示は維持しています。

## アバター制作 / Avatar Creation

オリジナルキャラクターのイラストをもとに、
VRoid Studioの標準素材および自作素材を使用して
3Dアバターを制作しました。

第三者から購入・ダウンロードした素材は使用していません。


## ロボット応用の制作範囲 / Robot Application

四足歩行ロボットの機体は、大学の国際共同開発
プロジェクトで制作したものです。

本リポジトリに収録するArduinoプログラムは、
MotionSyncの応用検討および実機動作検証のため、
生成AIによる実装支援を受けながら自身で作成・調整したものです。

他のチームメンバーが作成したソースコードは
含まれていません。

## Real-time Robot Control

MotionSyncの応用開発として、Webカメラによる
ジェスチャー認識と四足歩行ロボットの制御を連携させた。

Unity上の3Dアバターと実機ロボットを
リアルタイムに同時制御できることを確認した。

### Demo Video

[3D Avatar & Robot Control Demo](https://youtu.be/uqvUCALLE_4)

### System Architecture

Web Camera
    ↓
MotionSync (Python / MediaPipe)
    ├─ UDP → Unity → 3D Avatar
    └─ USB Serial → Arduino Uno
                      ↓
                    PCA9685
                      ↓
                Quadruped Robot

### Gesture Mapping

| Gesture | Command | Robot Action |
| --- | --- | --- |
| Fist | FORWARD | 対角前進歩行 |
| Open Hand | STOP | 歩行停止 |
| Peace | BACKWARD | 対角後進歩行 |

### Hardware

- Arduino Uno
- PCA9685
- サーボモータ8個
- 四足歩行ロボット（4脚×2自由度）

### Communication

- USB Serial: 115200 bps
- Command Interval: 100 ms（設定値）
- Communication Timeout: 500 ms（設定値）

### Technical Improvements

- サーボモータの個別キャリブレーション
- 1脚ずつの歩行および対角歩行の実装
- 接地時の押し付け動作による歩行改善
- ジェスチャー判定閾値の調整
- 待機状態における最大0.8秒の判定猶予
- キー入力による操作許可機能
- 認識消失・通信途絶時の停止処理の実装

### Robot Demo Setup

1. Arduino/MotionSync_Quadruped/
   MotionSync_Quadruped.ino をArduino Unoに書き込む。
2. Python/motionsync_sender_robot.py の
   ROBOT_PORTを使用環境に合わせて設定する。
3. Arduino IDEのシリアルモニタを閉じる。
4. motionsync_sender_robot.py を実行する。
5. パーの状態でCキーを押して校正する。
6. パーの状態でRキーを押して操作を許可する。
7. グー・パー・ピースでロボットを操作する。

停止後に歩行を再開する場合は、
パーの状態で再度Rキーを押す。

Spaceキーで停止、Qキーで終了する。

### Verification Results

- ジェスチャーによる実機前進：成功
- ジェスチャーによる実機後進：成功
- ジェスチャーによる歩行停止：成功
- 停止後の再操作：成功
- 3Dアバターと実機の同時制御：成功

通信途絶時の停止処理は実装済みであるが、
停止時間の定量的な評価は今後の課題とする。

### Limitations

- 左右旋回のジェスチャー連携は未実装。
- 実機での階段昇降は未検証。
- サーボの位置・姿勢フィードバック制御は未実装。
- USB切断後の自動再接続には未対応。
- 実機検証は開発環境で実施した。

### Safety Notes

実機動作の確認は、機体を支持した状態から開始する。
停止時にはPWM出力を解除するため、
機体の姿勢を維持できない場合がある。

外部サーボ電源をすぐに遮断できる環境で使用する。

### Collaboration

四足歩行ロボットの機体は、
九州工業大学とKMUTNBの国際PBLにおける共同制作物である。

MotionSyncとのジェスチャー連携は、
個人制作であるMotionSyncの応用開発として取り組んだ。
