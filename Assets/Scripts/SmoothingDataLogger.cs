
using UnityEngine;
using System.IO;
using System.Globalization;

[DefaultExecutionOrder(100)]
public class SmoothingDataLogger : MonoBehaviour
{
    public FullHandController controller;

    // 計測対象：人差し指の第二関節
    [Range(0, 14)]
    public int jointIndex = 4;

    // 計測時間（秒）
    public float recordingDuration = 10f;

    // CSVの保存先
    public string saveFolder = "";

    public bool isRecording = false;

    private float startTime;
    private StreamWriter writer;

    void Update()
    {
        // Rキーで記録開始
        if (Input.GetKeyDown(KeyCode.R))
        {
            if (!isRecording)
            {
                StartRecording();
            }
            else
            {
                StopRecording();
            }
        }
    }

    void StartRecording()
    {
        if (controller == null)
        {
            Debug.LogError("Controller is not assigned.");
            return;
        }

        if (!controller.isTracking)
        {
            Debug.LogWarning("Hand is not tracked.");
            return;
        }

        if (string.IsNullOrWhiteSpace(saveFolder))
        {
            Debug.LogError("Save folder is not assigned.");
            return;
        }

        Directory.CreateDirectory(saveFolder);

        // ファイル名に平滑化係数と日時を使用
        string smoothingText =
            controller.smoothing.ToString(
                "0.00",
                CultureInfo.InvariantCulture
            );

        string fileName =
            "smoothing_" + smoothingText + "_" +
            System.DateTime.Now.ToString(
                "yyyyMMdd_HHmmss_fff"
            ) + ".csv";

        string filePath =
            Path.Combine(saveFolder, fileName);

        writer = new StreamWriter(filePath);

        // CSVの見出し
        writer.WriteLine(
            "Time,RawAngle,SmoothedAngle,Smoothing,IsTracking"
        );

        startTime = Time.unscaledTime;
        isRecording = true;

        Debug.Log("Recording Started: " + filePath);
    }

    void LateUpdate()
    {
        if (!isRecording || writer == null)
            return;

        float elapsedTime =
            Time.unscaledTime - startTime;

        float rawAngle =
            controller.bendAngles[jointIndex];

        float smoothedAngle =
            controller.smoothedAngles[jointIndex];

        string line = string.Format(
            CultureInfo.InvariantCulture,
            "{0:F4},{1:F4},{2:F4},{3:F2},{4}",
            elapsedTime,
            rawAngle,
            smoothedAngle,
            controller.smoothing,
            controller.isTracking ? 1 : 0
        );

        writer.WriteLine(line);

        // 指定時間に達したら記録終了
        if (elapsedTime >= recordingDuration)
        {
            StopRecording();
        }
    }

    void StopRecording()
    {
        isRecording = false;

        if (writer != null)
        {
            writer.Flush();
            writer.Close();
            writer = null;
        }

        Debug.Log("Recording Completed");
    }

    void OnDisable()
    {
        if (isRecording)
        {
            StopRecording();
        }
    }
}
