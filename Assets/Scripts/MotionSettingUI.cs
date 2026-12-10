
using UnityEngine;
using UnityEngine.UI;
using TMPro;

public class MotionSettingsUI : MonoBehaviour
{
    // 左右のコントローラー
    public FullHandController rightController;
    public FullHandController leftController;

    // 操作用スライダー
    public Slider fingerSmoothingSlider;
    public Slider wristSmoothingSlider;
    public Slider twistDistributionSlider;

    // 設定値の表示
    public TMP_Text fingerSmoothingText;
    public TMP_Text wristSmoothingText;
    public TMP_Text twistDistributionText;

    void Start()
    {
        // 現在の設定値をスライダーに反映
        fingerSmoothingSlider.value =
            rightController.smoothing;

        wristSmoothingSlider.value =
            rightController.wristSmoothing;

        twistDistributionSlider.value =
            rightController.twistDistribution;

        // 値が変更されたときに関数を実行
        fingerSmoothingSlider.onValueChanged.AddListener(
            SetFingerSmoothing
        );

        wristSmoothingSlider.onValueChanged.AddListener(
            SetWristSmoothing
        );

        twistDistributionSlider.onValueChanged.AddListener(
            SetTwistDistribution
        );

        // 初期状態を左右の手とTextに反映
        SetFingerSmoothing(fingerSmoothingSlider.value);
        SetWristSmoothing(wristSmoothingSlider.value);
        SetTwistDistribution(twistDistributionSlider.value);
    }

    public void SetFingerSmoothing(float value)
    {
        rightController.smoothing = value;
        leftController.smoothing = value;

        fingerSmoothingText.text =
            $"Finger Smoothing: {value:F2}";
    }

    public void SetWristSmoothing(float value)
    {
        rightController.wristSmoothing = value;
        leftController.wristSmoothing = value;

        wristSmoothingText.text =
            $"Wrist Smoothing: {value:F2}";
    }

    public void SetTwistDistribution(float value)
    {
        rightController.twistDistribution = value;
        leftController.twistDistribution = value;

        twistDistributionText.text =
            $"Twist Distribution: {value:F2}";
    }

    public void ResetSettings()
    {
        fingerSmoothingSlider.value = 0.2f;
        wristSmoothingSlider.value = 0.2f;
        twistDistributionSlider.value = 0.7f;
    }

    void OnDestroy()
    {
        fingerSmoothingSlider.onValueChanged.RemoveListener(
            SetFingerSmoothing
        );

        wristSmoothingSlider.onValueChanged.RemoveListener(
            SetWristSmoothing
        );

        twistDistributionSlider.onValueChanged.RemoveListener(
            SetTwistDistribution
        );
    }
}
