
using UnityEngine;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Globalization;

public class FingersReceiver : MonoBehaviour
{
    // UDP通信のポート番号
    public int port = 5005;

    // 5本の指の関節
    public Transform[] fingerJoints = new Transform[5];

    // 受信した屈曲角度
    public float[] bendAngles = new float[5];

    private UdpClient udpClient;

    void Start()
    {
        udpClient = new UdpClient(
            new IPEndPoint(IPAddress.Loopback, port)
        );

        Debug.Log("Fingers Receiver Started");
    }

    void Update()
    {
        if (udpClient == null)
            return;

        // UDPデータの受信
        while (udpClient.Available > 0)
        {
            IPEndPoint remoteEP =
                new IPEndPoint(IPAddress.Any, 0);

            byte[] data = udpClient.Receive(ref remoteEP);

            string message = Encoding.UTF8.GetString(data);

            // カンマで文字列を分割
            string[] values = message.Split(',');

            // 5個のデータがあるか確認
            if (values.Length != 5)
                continue;

            float[] receivedAngles = new float[5];
            bool valid = true;

            // 文字列を数値に変換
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
            }

            // 正常なデータだけを使用
            if (valid)
            {
                bendAngles = receivedAngles;
            }
        }

        // 5本の指を回転させる
        for (int i = 0; i < 5; i++)
        {
            if (fingerJoints[i] != null)
            {
                fingerJoints[i].localRotation =
                    Quaternion.Euler(
                        0f, 0f, -bendAngles[i]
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
