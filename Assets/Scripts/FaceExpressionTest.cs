
using UnityEngine;
using UniVRM10;

public class FaceExpressionTest : MonoBehaviour
{
    [Header("VRM Avatar")]
    public Vrm10Instance vrmInstance;

    [Header("Expression Test")]

    [Range(0f, 1f)]
    public float rightBlink = 0f;

    [Range(0f, 1f)]
    public float leftBlink = 0f;

    [Range(0f, 1f)]
    public float mouthOpen = 0f;

    // 表情の識別キー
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

    void Update()
    {
        if (vrmInstance == null)
            return;

        // VRMの表情制御機能を取得
        var expression =
            vrmInstance.Runtime.Expression;

        // 右目の開閉
        expression.SetWeight(
            rightBlinkKey,
            rightBlink
        );

        // 左目の開閉
        expression.SetWeight(
            leftBlinkKey,
            leftBlink
        );

        // 口の開閉
        expression.SetWeight(
            mouthKey,
            mouthOpen
        );
    }
}
