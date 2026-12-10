
using UnityEngine;
using TMPro;
using System.Text;

public class MotionSyncUI : MonoBehaviour
{
    // 左右のモーションコントローラー
    public FullHandController rightController;
    public FullHandController leftController;

    // トラッキング状態の表示
    public TMP_Text rightTrackingText;
    public TMP_Text leftTrackingText;

    // 関節角度の表示
    public TMP_Text rightJointText;
    public TMP_Text leftJointText;

    // 表示色
    public Color trackingColor =
        new Color(0.3f, 0.9f, 0.6f);

    public Color lostColor =
        new Color(1.0f, 0.35f, 0.35f);

    // 指の名前
    private readonly string[] fingerNames =
    {
        "Thumb",
        "Index",
        "Middle",
        "Ring",
        "Pinky"
    };

    // 角度表示の更新間隔
    public float uiUpdateInterval = 0.1f;

    private float nextUpdateTime = 0f;

    void LateUpdate()
    {
        // トラッキング状態の更新
        UpdateTrackingStatus(
            rightController,
            rightTrackingText,
            "Right"
        );

        UpdateTrackingStatus(
            leftController,
            leftTrackingText,
            "Left"
        );

        // 関節角度は0.1秒ごとに更新
        if (Time.unscaledTime >= nextUpdateTime)
        {
            UpdateJointAngles(
                rightController,
                rightJointText,
                "RIGHT HAND"
            );

            UpdateJointAngles(
                leftController,
                leftJointText,
                "LEFT HAND"
            );

            nextUpdateTime =
                Time.unscaledTime + uiUpdateInterval;
        }
    }

    // トラッキング状態を更新
    void UpdateTrackingStatus(
        FullHandController controller,
        TMP_Text statusText,
        string handName)
    {
        if (controller == null || statusText == null)
        {
            return;
        }

        if (controller.isTracking)
        {
            statusText.text = handName + ": Tracking";
            statusText.color = trackingColor;
        }
        else
        {
            statusText.text =
                handName + ": Not Tracking";

            statusText.color = lostColor;
        }
    }

    // 関節角度を更新
    void UpdateJointAngles(
        FullHandController controller,
        TMP_Text jointText,
        string handName)
    {
        if (controller == null || jointText == null)
        {
            return;
        }

        StringBuilder builder = new StringBuilder();

        builder.AppendLine(handName);
        builder.AppendLine();

        // 5本の指を順番に処理
        for (int finger = 0; finger < 5; finger++)
        {
            builder.AppendLine(fingerNames[finger]);

            // 1本の指につき3関節
            for (int joint = 0; joint < 3; joint++)
            {
                int index = finger * 3 + joint;

                if (controller.isTracking)
                {
                    float angle =
                        controller.smoothedAngles[index];

                    builder.Append(
                        $"{angle:F1}°  "
                    );
                }
                else
                {
                    builder.Append("--°  ");
                }
            }

            builder.AppendLine();
            builder.AppendLine();
        }

        jointText.text = builder.ToString();
    }
}
