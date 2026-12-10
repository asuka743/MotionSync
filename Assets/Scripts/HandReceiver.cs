
using UnityEngine;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Globalization;

public class HandReceiver : MonoBehaviour
{
    // UDPの受信ポート
    public int port = 5005;

    // 受信した指の屈曲角度
    public float bendAngle = 0f;

    private UdpClient udpClient;

    void Start()
    {
        // UDPの受信を開始する
        udpClient = new UdpClient(
            new IPEndPoint(IPAddress.Loopback, port)
        );

        Debug.Log("UDP Receiver Started");
    }

    void Update()
    {
        if (udpClient == null)
            return;

        // 受信データがある場合だけ読み込む
        while (udpClient.Available > 0)
        {
            IPEndPoint remoteEP =
                new IPEndPoint(IPAddress.Any, 0);

            byte[] data = udpClient.Receive(ref remoteEP);

            // バイトデータを文字列に変換
            string message = Encoding.UTF8.GetString(data);

            // 文字列を数値に変換
            if (float.TryParse(
                message,
                NumberStyles.Float,
                CultureInfo.InvariantCulture,
                out float angle))
            {
                bendAngle = angle;
            }
        }

        // 受信した角度でCubeを回転
        transform.localRotation =
            Quaternion.Euler(0f, 0f, -bendAngle);
    }

    void OnDestroy()
    {
        // 終了時に通信を閉じる
        if (udpClient != null)
        {
            udpClient.Close();
            udpClient = null;
        }
    }
}
