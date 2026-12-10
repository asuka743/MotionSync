
using UnityEngine;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Globalization;

public class AvatarHandController : MonoBehaviour
{
    public int port = 5005;

    // 操作する5本の指のボーン
    public Transform[] fingerJoints = new Transform[5];

    // 各ボーンの回転軸
    public Vector3[] rotationAxes = new Vector3[5]
    {
        Vector3.back,
        Vector3.back,
        Vector3.back,
        Vector3.back,
        Vector3.back
    };

    // 受信した屈曲角度
    public float[] bendAngles = new float[5];

    // 平滑化係数
    [Range(0.01f, 1f)]
    public float smoothing = 0.2f;

    // 平滑化後の角度
    public float[] smoothedAngles = new float[5];

    // ボーンの初期回転
    private Quaternion[] initialRotations = new Quaternion[5];

    private UdpClient udpClient;
    private bool hasReceivedData = false;

    // 最後にデータを受信した時刻
    private float lastReceivedTime;

    // 認識消失と判断するまでの時間
    public float trackingTimeout = 0.5f;

    // トラッキング状態
    public bool isTracking = false;

    void Start()
    {
        // 各ボーンの初期姿勢を保存
        for (int i = 0; i < 5; i++)
        {
            if (fingerJoints[i] != null)
            {
                initialRotations[i] =
                    fingerJoints[i].localRotation;
            }
        }

        // UDP通信開始
        udpClient = new UdpClient(
            new IPEndPoint(IPAddress.Loopback, port)
        );

        Debug.Log("Avatar Hand Controller Started");
    }

    void Update()
    {
        if (udpClient == null)
            return;

        // Pythonからのデータを受信
        while (udpClient.Available > 0)
        {
            IPEndPoint remoteEP =
                new IPEndPoint(IPAddress.Any, 0);

            byte[] data = udpClient.Receive(ref remoteEP);

            string message = Encoding.UTF8.GetString(data);
            string[] values = message.Split(',');

            if (values.Length != 5)
                continue;

            float[] receivedAngles = new float[5];
            bool valid = true;

            for (int i = 0; i < 5; i++)
            {
                if (!float.TryParse(
                    values[i],
                    NumberStyles.Float,
                    CultureInfo.InvariantCulture,
                    out receivedAngles[i]))
                {
                    valid = false;
                    break;
                }

                if (float.IsNaN(receivedAngles[i]) ||
                    float.IsInfinity(receivedAngles[i]))
                {
                    valid = false;
                    break;
                }
            }

            // 正常なデータを受信した場合
            if (valid)
            {
                bendAngles = receivedAngles;

                lastReceivedTime = Time.unscaledTime;
                isTracking = true;

                // 最初の受信時だけ初期値を設定
                if (!hasReceivedData)
                {
                    for (int i = 0; i < 5; i++)
                    {
                        smoothedAngles[i] = bendAngles[i];
                    }

                    hasReceivedData = true;
                }
            }
        }
    }

    void LateUpdate()
{
    if (!hasReceivedData)
        return;

    // 一定時間データが届かなければ
    // トラッキング消失と判断する
    if (Time.unscaledTime - lastReceivedTime
        > trackingTimeout)
    {
        isTracking = false;
    }

    for (int i = 0; i < 5; i++)
    {
        // 目標となる関節角度
        float targetAngle;

        if (isTracking)
        {
            targetAngle = bendAngles[i];
        }
        else
        {
            targetAngle = 0f;
        }

        // 平滑化
        smoothedAngles[i] = Mathf.Lerp(
            smoothedAngles[i],
            targetAngle,
            smoothing
        );

        if (fingerJoints[i] != null)
        {
            float angle = Mathf.Clamp(
                smoothedAngles[i], 0f, 110f
            );

            fingerJoints[i].localRotation =
                initialRotations[i] *
                Quaternion.AngleAxis(
                    angle,
                    rotationAxes[i]
                );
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
