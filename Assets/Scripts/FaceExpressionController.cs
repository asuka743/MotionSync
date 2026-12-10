
using UnityEngine;
using UniVRM10;
using System;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Globalization;

public class FaceExpressionController : MonoBehaviour
{
    [Header("VRM Avatar")]
    public Vrm10Instance vrmInstance;
    public Transform gazeTarget;

    [Header("UDP Settings")]
    public int port = 5007;
    public float receiveTimeout = 0.5f;

    [Header("Gaze Settings")]
    public float gazeHorizontalRange = 3.0f;
    public float gazeVerticalRange = 0.6f;

    public bool invertGazeX = false;
    public bool invertGazeY = false;

    [Header("Expression Settings")]
    [Range(0f, 1f)]
    public float expressionSmoothing = 1.0f;

    [Header("Received Values")]
    public float rightBlink;
    public float leftBlink;
    public float mouthOpen;
    public float gazeX;
    public float gazeY;

    public bool receivingData;

    private UdpClient udpClient;

    private Vector3 initialGazePosition;

    private float lastReceiveTime =
        float.NegativeInfinity;

    private float currentRightBlink;
    private float currentLeftBlink;
    private float currentMouthOpen;

    private ExpressionKey rightBlinkKey =
        ExpressionKey.CreateFromPreset(
            ExpressionPreset.blinkRight
        );

    private ExpressionKey leftBlinkKey =
        ExpressionKey.CreateFromPreset(
            ExpressionPreset.blinkLeft
        );

    private ExpressionKey mouthKey =
        ExpressionKey.CreateFromPreset(
            ExpressionPreset.aa
        );

    void Start()
    {
        if (vrmInstance == null ||
            gazeTarget == null)
        {
            Debug.LogError(
                "VRM Instance or Gaze Target is missing."
            );

            enabled = false;
            return;
        }

        // 正面視線の位置を保存
        initialGazePosition = gazeTarget.position;

        // UDP受信を開始
        try
        {
            udpClient = new UdpClient(
                new IPEndPoint(
                    IPAddress.Loopback, port
                )
            );

            udpClient.Client.Blocking = false;

            Debug.Log(
                "Face UDP Receiver Started: " + port
            );
        }
        catch (SocketException e)
        {
            Debug.LogError(
                "Face UDP Error: " + e.Message
            );

            enabled = false;
        }
    }

    void Update()
    {
        if (udpClient == null)
            return;

        ReceiveData();

        // 通信途絶の判定
        receivingData =
            Time.unscaledTime - lastReceiveTime
            <= receiveTimeout;

        // 通信が途絶えた場合は初期値へ戻す
        if (!receivingData)
        {
            rightBlink = 0f;
            leftBlink = 0f;
            mouthOpen = 0f;
            gazeX = 0f;
            gazeY = 0f;
        }

        ApplyExpression();
        ApplyGaze();
    }

    void ReceiveData()
    {
        IPEndPoint remoteEndPoint =
            new IPEndPoint(IPAddress.Any, 0);

        try
        {
            // 受信済みのデータを読み取る
            while (udpClient.Available > 0)
            {
                byte[] data = udpClient.Receive(
                    ref remoteEndPoint
                );

                string message =
                    Encoding.UTF8.GetString(data);

                string[] values = message.Split(',');

                if (values.Length != 5)
                    continue;

                float[] parsed = new float[5];

                bool valid = true;

                for (int i = 0; i < 5; i++)
                {
                    if (!float.TryParse(
                        values[i],
                        NumberStyles.Float,
                        CultureInfo.InvariantCulture,
                        out parsed[i]
                    ))
                    {
                        valid = false;
                        break;
                    }

                    if (float.IsNaN(parsed[i]) ||
                        float.IsInfinity(parsed[i]))
                    {
                        valid = false;
                        break;
                    }
                }

                if (!valid)
                    continue;

                rightBlink =
                    Mathf.Clamp01(parsed[0]);

                leftBlink =
                    Mathf.Clamp01(parsed[1]);

                mouthOpen =
                    Mathf.Clamp01(parsed[2]);

                gazeX =
                    Mathf.Clamp(parsed[3], -1f, 1f);

                gazeY =
                    Mathf.Clamp(parsed[4], -1f, 1f);

                lastReceiveTime = Time.unscaledTime;
            }
        }
        catch (SocketException e)
        {
            if (e.SocketErrorCode !=
                SocketError.WouldBlock)
            {
                Debug.LogWarning(e.Message);
            }
        }
    }

    void ApplyExpression()
    {
        // 表情の平滑化
        currentRightBlink = Mathf.Lerp(
            currentRightBlink,
            rightBlink,
            expressionSmoothing
        );

        currentLeftBlink = Mathf.Lerp(
            currentLeftBlink,
            leftBlink,
            expressionSmoothing
        );

        currentMouthOpen = Mathf.Lerp(
            currentMouthOpen,
            mouthOpen,
            expressionSmoothing
        );

        var expression =
            vrmInstance.Runtime.Expression;

        expression.SetWeight(
            rightBlinkKey,
            currentRightBlink
        );

        expression.SetWeight(
            leftBlinkKey,
            currentLeftBlink
        );

        expression.SetWeight(
            mouthKey,
            currentMouthOpen
        );
    }

    void ApplyGaze()
    {
        float x = invertGazeX ? -gazeX : gazeX;
        float y = invertGazeY ? -gazeY : gazeY;

        Vector3 offset = new Vector3(
            x * gazeHorizontalRange,
            y * gazeVerticalRange,
            0f
        );

        gazeTarget.position =
            initialGazePosition + offset;
    }

    void OnDisable()
    {
        if (udpClient != null)
        {
            udpClient.Close();
            udpClient = null;
        }
    }
}
