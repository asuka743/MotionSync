
using UnityEngine;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Globalization;

public class FullHandController : MonoBehaviour
{
    private const int JointCount = 15;

    public int port = 5005;

    // 指のボーンと回転設定
    public Transform[] fingerJoints = new Transform[JointCount];
    public Vector3[] rotationAxes = new Vector3[JointCount];
    public float[] maxAngles = new float[JointCount];

    // 各関節の角度補正係数
    public float[] angleGains = new float[JointCount]
    {
        1f, 1f, 1f,
        1f, 1f, 1f,
        1f, 1f, 1f,
        1f, 1f, 1f,
        1f, 1f, 1f
    };

    // 指の角度
    public float[] bendAngles = new float[JointCount];
    public float[] smoothedAngles = new float[JointCount];

    [Range(0.01f, 1f)]
    public float smoothing = 0.2f;

    // 手首の設定
    public Transform wristJoint;
    public Transform referenceCamera;

    // 前腕のボーン
    public Transform forearmJoint;

    // 前腕のねじれの回転軸
    public Vector3 forearmTwistAxis = Vector3.right;

    // 前腕に回転を分担させる割合
    [Range(0f, 1f)]
    public float twistDistribution = 0.7f;

    // 前腕の初期回転
    private Quaternion initialForearmRotation;

    [Range(0.01f, 1f)]
    public float wristSmoothing = 0.2f;

    [Range(0f, 180f)]
    public float maxWristAngle = 90f;

    // トラッキング状態
    public float trackingTimeout = 0.5f;
    public bool isTracking = false;
    public bool wristTracking = false;

    private float lastReceivedTime;
    private bool hasReceivedData = false;

    // 指の初期回転
    private Quaternion[] initialRotations =
        new Quaternion[JointCount];

    // 手首の初期回転と相対回転
    private Quaternion initialWristRotation;
    private Quaternion targetWristDelta = Quaternion.identity;
    private Quaternion smoothedWristDelta = Quaternion.identity;

    private UdpClient udpClient;

    void Reset()
    {
        for (int i = 0; i < JointCount; i++)
        {
            rotationAxes[i] = Vector3.back;
            maxAngles[i] = 110f;
        }
    }

    void Start()
    {
        // 指の初期姿勢を保存
        for (int i = 0; i < JointCount; i++)
        {
            if (fingerJoints[i] != null)
            {
                initialRotations[i] =
                    fingerJoints[i].localRotation;
            }
        }

        // 手首の初期姿勢を保存
        if (wristJoint != null)
        {
            initialWristRotation =
                wristJoint.localRotation;
        }

        // 前腕の初期姿勢を保存
        if (forearmJoint != null)
        {
            initialForearmRotation =
                forearmJoint.localRotation;
        }

        // カメラが未登録ならMain Cameraを使用
        if (referenceCamera == null && Camera.main != null)
        {
            referenceCamera = Camera.main.transform;
        }

        // UDP通信開始
        udpClient = new UdpClient(
            new IPEndPoint(IPAddress.Loopback, port)
        );

        Debug.Log("Full Hand Controller Started");
    }

    // MediaPipeの座標をUnityのカメラ座標へ変換
    Vector3 ConvertVector(float x, float y, float z)
    {
        return new Vector3(x, -y, z);
    }

    // 指定した軸を中心とするねじれ成分を抽出
    Quaternion ExtractTwist(
        Quaternion rotation,
        Vector3 axis)
    {
        axis = axis.normalized;

        Vector3 rotationVector = new Vector3(
            rotation.x,
            rotation.y,
            rotation.z
        );

        //  回転のベクトル成分を指定軸に射影
        Vector3 projection = Vector3.Project(
            rotationVector,
            axis
        );

        Quaternion twist = new Quaternion(
            projection.x,
            projection.y,
            projection.z,
            rotation.w
        );

        float length = Mathf.Sqrt(
            twist.x * twist.x +
            twist.y * twist.y +
            twist.z * twist.z +
            twist.w * twist.w
        );

        // ゼロ除算を防止
        if (length < 0.000001f)
            return Quaternion.identity;

        return new Quaternion(
            twist.x / length,
            twist.y / length,
            twist.z / length,
            twist.w / length
        );
    }

    void Update()
    {
        if (udpClient == null)
            return;

        while (udpClient.Available > 0)
        {
            IPEndPoint remoteEP =
                new IPEndPoint(IPAddress.Any, 0);

            byte[] data = udpClient.Receive(ref remoteEP);

            string message = Encoding.UTF8.GetString(data);
            string[] values = message.Split(',');

            // 15個または27個のデータに対応
            if (values.Length != 15 &&
                values.Length != 27)
                continue;

            float[] received = new float[values.Length];
            bool valid = true;

            // 全データを数値に変換
            for (int i = 0; i < values.Length; i++)
            {
                if (!float.TryParse(
                    values[i],
                    NumberStyles.Float,
                    CultureInfo.InvariantCulture,
                    out received[i]))
                {
                    valid = false;
                    break;
                }

                if (float.IsNaN(received[i]) ||
                    float.IsInfinity(received[i]))
                {
                    valid = false;
                    break;
                }
            }

            if (!valid)
                continue;

            // 最初の15個は指の角度
            for (int i = 0; i < JointCount; i++)
            {
                bendAngles[i] = received[i];
            }

            lastReceivedTime = Time.unscaledTime;
            isTracking = true;

            if (!hasReceivedData)
            {
                for (int i = 0; i < JointCount; i++)
                {
                    smoothedAngles[i] = Mathf.Clamp(
                    bendAngles[i] * angleGains[i],
                    0f, maxAngles[i]
    );  
                }

                hasReceivedData = true;
            }

            // 27個の場合は手首の向きも取得
            wristTracking = false;

            if (received.Length == 27)
            {
                // 現在のY軸とZ軸
                Vector3 currentY = ConvertVector(
                    received[15],
                    received[16],
                    received[17]
                );

                Vector3 currentZ = ConvertVector(
                    received[18],
                    received[19],
                    received[20]
                );

                // 基準姿勢のY軸とZ軸
                Vector3 baselineY = ConvertVector(
                    received[21],
                    received[22],
                    received[23]
                );

                Vector3 baselineZ = ConvertVector(
                    received[24],
                    received[25],
                    received[26]
                );

                // 不正な座標軸を除外
                if (currentY.sqrMagnitude > 0.5f &&
                    currentZ.sqrMagnitude > 0.5f &&
                    baselineY.sqrMagnitude > 0.5f &&
                    baselineZ.sqrMagnitude > 0.5f &&
                    Vector3.Cross(currentY, currentZ)
                        .sqrMagnitude > 0.1f &&
                    Vector3.Cross(baselineY, baselineZ)
                        .sqrMagnitude > 0.1f)
                {
                    // 座標軸から回転姿勢を生成
                    Quaternion currentRotation =
                        Quaternion.LookRotation(
                            currentZ, currentY
                        );

                    Quaternion baselineRotation =
                        Quaternion.LookRotation(
                            baselineZ, baselineY
                        );

                    // 基準姿勢からの相対回転
                    targetWristDelta =
                        currentRotation *
                        Quaternion.Inverse(baselineRotation);

                    wristTracking = true;
                }
            }
        }
    }

    void LateUpdate()
    {
        if (!hasReceivedData)
            return;

        // トラッキング消失の判定
        if (Time.unscaledTime - lastReceivedTime
            > trackingTimeout)
        {
            isTracking = false;
            wristTracking = false;
        }

        // 指の15関節を制御
        for (int i = 0; i < JointCount; i++)
        {
            float targetAngle =
            isTracking
            ? bendAngles[i] * angleGains[i]
            : 0f;

            targetAngle = Mathf.Clamp(
                targetAngle, 0f, maxAngles[i]
            );

            smoothedAngles[i] = smoothedAngles[i] * (1f - smoothing) + targetAngle * smoothing;
            );

            if (fingerJoints[i] != null)
            {
                fingerJoints[i].localRotation =
                    initialRotations[i] *
                    Quaternion.AngleAxis(
                        smoothedAngles[i],
                        rotationAxes[i]
                    );
            }
        }

        // 手首の制御
        if (wristJoint != null)
        {
            Quaternion target = Quaternion.identity;

            if (isTracking && wristTracking)
            {
                target = targetWristDelta;
            }

            // 過剰な回転を制限
            target = Quaternion.RotateTowards(
                Quaternion.identity,
                target,
                maxWristAngle
            );

            // 手首の回転を平滑化
            smoothedWristDelta = Quaternion.Slerp(
                smoothedWristDelta,
                target,
                wristSmoothing
            );

            // カメラ座標系からワールド座標系へ変換
            Quaternion cameraRotation =
                referenceCamera != null
                ? referenceCamera.rotation
                : Quaternion.identity;

            Quaternion worldDelta =
                cameraRotation *
                smoothedWristDelta *
                Quaternion.Inverse(cameraRotation);

            // 前腕と手首の回転を分離する
            if (forearmJoint != null &&
            wristJoint.parent == forearmJoint)
            {
                // 前腕の親ボーンの回転
                Quaternion forearmParentRotation =
                forearmJoint.parent != null
                ? forearmJoint.parent.rotation
                : Quaternion.identity;

                // 前腕の基準姿勢（ワールド座標）
                Quaternion baseForearmWorld =
                forearmParentRotation *
                initialForearmRotation;

                // 前腕の長軸をワールド座標に変換
                Vector3 twistAxisWorld =
                baseForearmWorld *
                forearmTwistAxis.normalized;

                // ねじれ成分を抽出
                Quaternion twist = ExtractTwist(
                    worldDelta,
                    twistAxisWorld
                );

                // 前腕に分担させる回転
                Quaternion distributedTwist =
                    Quaternion.Slerp(
                        Quaternion.identity,
                        twist,
                        twistDistribution
                    );

                // 前腕の回転を適用
                forearmJoint.rotation =
                distributedTwist *
                baseForearmWorld;

                // 手首の目標姿勢
                Quaternion targetWristWorld =
                worldDelta *
                baseForearmWorld *
                initialWristRotation;

                // 前腕の回転を考慮して手首を制御
                wristJoint.rotation = targetWristWorld;
            }
            else
            {
                // 前腕が未登録の場合は従来の処理
                Quaternion parentRotation =
                    wristJoint.parent != null
                    ? wristJoint.parent.rotation
                    : Quaternion.identity;

                wristJoint.localRotation =
                    Quaternion.Inverse(parentRotation) *
                    worldDelta *
                    parentRotation *
                    initialWristRotation;
            }
                

        }
    }

    void OnDestroy()
    {
        if (udpClient != null)
        {
            udpClient.Close();
            udpClient = null;
        }
    }
}
