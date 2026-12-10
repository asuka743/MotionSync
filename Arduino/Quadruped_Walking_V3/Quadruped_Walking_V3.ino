
#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>
#include <string.h>
#include <stdlib.h>

Adafruit_PWMServoDriver pwm(0x40);

// =====================================
// 基本設定
// =====================================

const int LEG_COUNT = 4;
const int SERVO_HZ = 50;
const int UPDATE_MS = 20;

// 暫定的なパルス幅の制限
const int HARD_MIN_US = 1000;
const int HARD_MAX_US = 2000;

// シリアルモニタから変更可能
int moveTime = 400;
int stridePercent = 20;
int liftPercent = 20;


// =====================================
// チャンネル番号
// 順番：LF, LR, RF, RR
// =====================================

const int V_CH[4] = {2, 3, 14, 15};
const int H_CH[4] = {6, 7, 10, 11};


// =====================================
// 垂直サーボの設定
// =====================================

int V_UP[4]     = {2000, 1550, 1850, 1850};
int V_CENTER[4] = {1650, 1600, 1550, 1550};
int V_DOWN[4]   = {1500, 1620, 1400, 1400};

// true : パルス増加で上向き
// false: パルス増加で下向き
// CH14は仮設定
const bool V_POSITIVE_UP[4] = {
    true, false, true, true
};


// =====================================
// 水平サーボの設定
// =====================================

int H_FRONT[4]  = {2000, 1700, 1000, 1350};
int H_CENTER[4] = {1500, 1500, 1425, 1500};
int H_BACK[4]   = {1300, 1200, 1650, 2000};

// true : パルス増加で前方
// false: パルス増加で後方
const bool H_POSITIVE_FRONT[4] = {
    true, true, false, false
};


// =====================================
// 歩行順序
// RR → RF → LR → LF
// =====================================

const int WALK_ORDER[4] = {3, 2, 1, 0};

const char* LEG_NAME[4] = {
    "LF", "LR", "RF", "RR"
};


// =====================================
// 現在の指令値
// =====================================

int currentV[4];
int currentH[4];

bool walking = false;

// 選択中のチャンネル
int selectedLeg = 0;
char selectedAxis = 'V';

// シリアル受信用
char input[64];
uint8_t inputLength = 0;
bool overflow = false;


// =====================================
// 全サーボ停止
// =====================================

void stopAll()
{
    walking = false;

    for (int ch = 0; ch < 16; ch++)
    {
        pwm.setPWM(ch, 0, 4096);
    }

    Serial.println(F("STOP"));
}


// =====================================
// 動作中の停止確認
// =====================================

bool checkStop()
{
    while (Serial.available() > 0)
    {
        char cmd = Serial.read();

        // 動作中に別の入力があれば停止
        if (cmd != '\n' && cmd != '\r')
        {
            stopAll();

            inputLength = 0;

            // 残りの入力を改行まで破棄
            overflow = true;

            if (cmd != 's' && cmd != 'S')
            {
                Serial.println(
                    F("Stopped by new input")
                );
            }

            return true;
        }
    }

    return false;
}


// =====================================
// パルス幅の補間
// =====================================

int interpolate(int from, int to, float ratio)
{
    return from + (int)((to - from) * ratio);
}

int getUp(int leg)
{
    return interpolate(
        V_CENTER[leg],
        V_UP[leg],
        liftPercent / 100.0f
    );
}

int getDown(int leg)
{
    return interpolate(
        V_CENTER[leg],
        V_DOWN[leg],
        liftPercent / 100.0f
    );
}

int getFront(int leg)
{
    return interpolate(
        H_CENTER[leg],
        H_FRONT[leg],
        stridePercent / 100.0f
    );
}

int getBack(int leg)
{
    return interpolate(
        H_CENTER[leg],
        H_BACK[leg],
        stridePercent / 100.0f
    );
}


// =====================================
// 現在の指令値を出力
// =====================================

void writeAll()
{
    for (int i = 0; i < LEG_COUNT; i++)
    {
        pwm.writeMicroseconds(
            V_CH[i],
            currentV[i]
        );

        pwm.writeMicroseconds(
            H_CH[i],
            currentH[i]
        );
    }
}


// =====================================
// 滑らかな移動
// =====================================

bool moveSmooth(
    const int targetV[],
    const int targetH[],
    int duration
)
{
    int startV[4];
    int startH[4];

    for (int i = 0; i < LEG_COUNT; i++)
    {
        startV[i] = currentV[i];
        startH[i] = currentH[i];
    }

    int steps = max(1, duration / UPDATE_MS);

    for (int step = 1; step <= steps; step++)
    {
        if (checkStop())
        {
            return false;
        }

        float ratio = (float)step / steps;

        for (int i = 0; i < LEG_COUNT; i++)
        {
            currentV[i] = interpolate(
                startV[i],
                targetV[i],
                ratio
            );

            currentH[i] = interpolate(
                startH[i],
                targetH[i],
                ratio
            );
        }

        writeAll();

        delay(UPDATE_MS);
    }

    return true;
}


// =====================================
// 通常姿勢
// =====================================

bool homePosition()
{
    Serial.println(F("HOME"));

    return moveSmooth(
        V_CENTER,
        H_CENTER,
        800
    );
}


// =====================================
// 脚1本分の歩行動作
// =====================================


bool walkLeg(int leg, bool forward)
{
    int targetV[4];
    int targetH[4];

    // 他の脚の位置を維持
    for (int i = 0; i < LEG_COUNT; i++)
    {
        targetV[i] = currentV[i];
        targetH[i] = currentH[i];
    }

    Serial.print(F("Moving leg: "));
    Serial.println(LEG_NAME[leg]);

    // STEP 1：脚を持ち上げる
    targetV[leg] = getUp(leg);

    if (!moveSmooth(
        targetV, targetH, moveTime))
    {
        return false;
    }

    // STEP 2：脚を前後に出す
    if (forward)
    {
        targetH[leg] = getFront(leg);
    }
    else
    {
        targetH[leg] = getBack(leg);
    }

    if (!moveSmooth(
        targetV, targetH, moveTime))
    {
        return false;
    }

    // STEP 3：脚を下ろす
    targetV[leg] = getDown(leg);

    if (!moveSmooth(
        targetV, targetH, moveTime))
    {
        return false;
    }

    // STEP 4：地面を蹴る方向に動かす
    if (forward)
    {
        targetH[leg] = getBack(leg);
    }
    else
    {
        targetH[leg] = getFront(leg);
    }

    if (!moveSmooth(
        targetV, targetH, moveTime))
    {
        return false;
    }

    return true;
}



// =====================================
// 4脚の歩行
// =====================================

bool walkCycle(bool forward)
{
    for (int i = 0; i < LEG_COUNT; i++)
    {
        if (!walking || checkStop())
        {
            return false;
        }

        int leg = WALK_ORDER[i];

        if (!walkLeg(leg, forward))
        {
            return false;
        }
    }

    Serial.println(F("Cycle complete"));

    return true;
}


// =====================================
// 垂直サーボの設定表示
// =====================================

void showVertical(int leg)
{
    Serial.print(F("CH"));
    Serial.print(V_CH[leg]);
    Serial.print(F(" "));
    Serial.print(LEG_NAME[leg]);
    Serial.println(F("_V"));

    Serial.print(F("V_UP     = "));
    Serial.println(V_UP[leg]);

    Serial.print(F("V_CENTER = "));
    Serial.println(V_CENTER[leg]);

    Serial.print(F("V_DOWN   = "));
    Serial.println(V_DOWN[leg]);

    Serial.print(F("V_MAX    = "));
    Serial.println(
        max(V_UP[leg], V_DOWN[leg])
    );

    Serial.print(F("V_MIN    = "));
    Serial.println(
        min(V_UP[leg], V_DOWN[leg])
    );

    Serial.println(F("----------------"));
}


// =====================================
// 水平サーボの設定表示
// =====================================

void showHorizontal(int leg)
{
    Serial.print(F("CH"));
    Serial.print(H_CH[leg]);
    Serial.print(F(" "));
    Serial.print(LEG_NAME[leg]);
    Serial.println(F("_H"));

    Serial.print(F("H_FRONT  = "));
    Serial.println(H_FRONT[leg]);

    Serial.print(F("H_CENTER = "));
    Serial.println(H_CENTER[leg]);

    Serial.print(F("H_BACK   = "));
    Serial.println(H_BACK[leg]);

    Serial.print(F("H_MAX    = "));
    Serial.println(
        max(H_FRONT[leg], H_BACK[leg])
    );

    Serial.print(F("H_MIN    = "));
    Serial.println(
        min(H_FRONT[leg], H_BACK[leg])
    );

    Serial.println(F("----------------"));
}


// =====================================
// 選択中のサーボを表示
// =====================================

void showSelected()
{
    if (selectedAxis == 'V')
    {
        showVertical(selectedLeg);
    }
    else
    {
        showHorizontal(selectedLeg);
    }
}


// =====================================
// 全設定の表示
// =====================================

void showAll()
{
    for (int i = 0; i < LEG_COUNT; i++)
    {
        showVertical(i);
        showHorizontal(i);
    }

    Serial.print(F("Speed  = "));
    Serial.println(moveTime);

    Serial.print(F("Stride = "));
    Serial.print(stridePercent);
    Serial.println(F("%"));

    Serial.print(F("Lift   = "));
    Serial.print(liftPercent);
    Serial.println(F("%"));
}


// =====================================
// CH番号から脚を選択
// =====================================

void selectChannel(int channel)
{
    for (int i = 0; i < LEG_COUNT; i++)
    {
        if (V_CH[i] == channel)
        {
            selectedLeg = i;
            selectedAxis = 'V';

            showSelected();
            return;
        }

        if (H_CH[i] == channel)
        {
            selectedLeg = i;
            selectedAxis = 'H';

            showSelected();
            return;
        }
    }

    Serial.println(F("ERROR: Invalid channel"));
}


// =====================================
// 最大値・最小値の変更
// =====================================

void changeLimit(
    char axis,
    bool isMax,
    int value
)
{
    if (selectedAxis != axis)
    {
        Serial.println(F("ERROR: Wrong axis"));
        return;
    }

    if (value < HARD_MIN_US ||
        value > HARD_MAX_US)
    {
        Serial.println(F("ERROR: Out of range"));
        return;
    }

    int i = selectedLeg;

    int center;

    if (axis == 'V')
    {
        center = V_CENTER[i];
    }
    else
    {
        center = H_CENTER[i];
    }

    // MIN <= CENTER <= MAX を維持

    if ((isMax && value < center) ||
        (!isMax && value > center))
    {
        Serial.println(F("ERROR: Invalid limit"));
        return;
    }


    // 垂直方向

    if (axis == 'V')
    {
        if (isMax == V_POSITIVE_UP[i])
        {
            V_UP[i] = value;
        }
        else
        {
            V_DOWN[i] = value;
        }
    }


    // 水平方向

    else
    {
        if (isMax == H_POSITIVE_FRONT[i])
        {
            H_FRONT[i] = value;
        }
        else
        {
            H_BACK[i] = value;
        }
    }

    Serial.println(F("Limit updated"));

    showSelected();
}


// =====================================
// CENTERの変更
// =====================================

void changeCenter(int value)
{
    int i = selectedLeg;

    int lower;
    int upper;

    if (selectedAxis == 'V')
    {
        lower = min(V_UP[i], V_DOWN[i]);
        upper = max(V_UP[i], V_DOWN[i]);
    }
    else
    {
        lower = min(H_FRONT[i], H_BACK[i]);
        upper = max(H_FRONT[i], H_BACK[i]);
    }

    if (value < lower || value > upper)
    {
        Serial.println(F("ERROR: Invalid center"));
        return;
    }

    if (selectedAxis == 'V')
    {
        V_CENTER[i] = value;
    }
    else
    {
        H_CENTER[i] = value;
    }

    Serial.println(F("Center updated"));

    showSelected();
}


// =====================================
// 数値の読み取り
// =====================================

bool parseNumber(const char* text, int &value)
{
    if (text == NULL)
    {
        return false;
    }

    int length = strlen(text);

    if (length == 0 || length > 4)
    {
        return false;
    }

    for (int i = 0; i < length; i++)
    {
        if (text[i] < '0' || text[i] > '9')
        {
            return false;
        }
    }

    value = atoi(text);

    return true;
}


// =====================================
// コマンド一覧
// =====================================

void showHelp()
{
    Serial.println(F("Commands:"));

    Serial.println(F("f: Forward one cycle"));
    Serial.println(F("b: Backward one cycle"));
    Serial.println(F("c: Home position"));
    Serial.println(F("s: Stop"));

    Serial.println(F("ch 2"));
    Serial.println(F("vmax 2000"));
    Serial.println(F("vmin 1500"));
    Serial.println(F("hmax 2000"));
    Serial.println(F("hmin 1300"));
    Serial.println(F("center 1650"));

    Serial.println(F("speed 400"));
    Serial.println(F("stride 20"));
    Serial.println(F("lift 20"));

    Serial.println(F("show: Selected servo"));
    Serial.println(F("list: All settings"));
    Serial.println(F("help: Commands"));
}


// =====================================
// 歩行開始
// =====================================

void startWalking(bool forward)
{
    if (forward)
    {
        Serial.println(F("FORWARD"));
    }
    else
    {
        Serial.println(F("BACKWARD"));
    }

    walking = true;

    if (!homePosition())
    {
        return;
    }

    walkCycle(forward);

    stopAll();
}


// =====================================
// コマンド処理
// =====================================

void processCommand(char* cmd)
{
    // 大文字を小文字に変換

    for (int i = 0; cmd[i] != '\0'; i++)
    {
        if (cmd[i] >= 'A' && cmd[i] <= 'Z')
        {
            cmd[i] = cmd[i] - 'A' + 'a';
        }
    }

    char* key = strtok(cmd, " \t");
    char* arg = strtok(NULL, " \t");
    char* extra = strtok(NULL, " \t");

    if (key == NULL)
    {
        return;
    }

    if (extra != NULL)
    {
        Serial.println(F("ERROR: Invalid command"));
        return;
    }


    // ---------------------------------
    // 数値なしのコマンド
    // ---------------------------------

    if (arg == NULL)
    {
        if (strcmp(key, "f") == 0 ||
            strcmp(key, "forward") == 0)
        {
            startWalking(true);
        }

        else if (strcmp(key, "b") == 0 ||
                 strcmp(key, "backward") == 0)
        {
            startWalking(false);
        }

        else if (strcmp(key, "c") == 0)
        {
            homePosition();
            stopAll();
        }

        else if (strcmp(key, "s") == 0 ||
                 strcmp(key, "stop") == 0)
        {
            stopAll();
        }

        else if (strcmp(key, "show") == 0)
        {
            showSelected();
        }

        else if (strcmp(key, "list") == 0)
        {
            showAll();
        }

        else if (strcmp(key, "help") == 0)
        {
            showHelp();
        }

        else
        {
            Serial.println(F("ERROR: Unknown command"));
        }

        return;
    }


    // ---------------------------------
    // 数値付きコマンド
    // ---------------------------------

    int value = 0;

    if (!parseNumber(arg, value))
    {
        Serial.println(F("ERROR: Invalid number"));
        return;
    }

    if (strcmp(key, "ch") == 0)
    {
        selectChannel(value);
    }

    else if (strcmp(key, "vmax") == 0)
    {
        changeLimit('V', true, value);
    }

    else if (strcmp(key, "vmin") == 0)
    {
        changeLimit('V', false, value);
    }

    else if (strcmp(key, "hmax") == 0)
    {
        changeLimit('H', true, value);
    }

    else if (strcmp(key, "hmin") == 0)
    {
        changeLimit('H', false, value);
    }

    else if (strcmp(key, "center") == 0)
    {
        changeCenter(value);
    }

    else if (strcmp(key, "speed") == 0 &&
             value >= 300 && value <= 2000)
    {
        moveTime = value;

        Serial.print(F("Speed = "));
        Serial.println(moveTime);
    }

    else if (strcmp(key, "stride") == 0 &&
             value >= 1 && value <= 100)
    {
        stridePercent = value;

        Serial.print(F("Stride = "));
        Serial.println(stridePercent);
    }

    else if (strcmp(key, "lift") == 0 &&
             value >= 1 && value <= 100)
    {
        liftPercent = value;

        Serial.print(F("Lift = "));
        Serial.println(liftPercent);
    }

    else
    {
        Serial.println(F("ERROR: Invalid setting"));
    }
}


// =====================================
// 初期化
// =====================================

void setup()
{
    Serial.begin(115200);

    Wire.begin();

    if (!pwm.begin())
    {
        Serial.println(
            F("PCA9685 connection failed")
        );

        while (true)
        {
            delay(100);
        }
    }

    stopAll();

    pwm.setOscillatorFrequency(27000000UL);
    pwm.setPWMFreq(SERVO_HZ);

    stopAll();

    for (int i = 0; i < LEG_COUNT; i++)
    {
        currentV[i] = V_CENTER[i];
        currentH[i] = H_CENTER[i];
    }

    Serial.println(
        F("Quadruped Walking V3 Ready")
    );

    showHelp();
}


// =====================================
// メインループ
// =====================================

void loop()
{
    while (Serial.available() > 0)
    {
        char received = Serial.read();

        if (received == '\n')
        {
            if (!overflow)
            {
                input[inputLength] = '\0';

                inputLength = 0;

                processCommand(input);
            }
            else
            {
                inputLength = 0;
                overflow = false;
            }
        }

        else if (received != '\r')
        {
            if (!overflow)
            {
                if (inputLength < sizeof(input) - 1)
                {
                    input[inputLength++] = received;
                }
                else
                {
                    inputLength = 0;
                    overflow = true;

                    stopAll();

                    Serial.println(
                        F("ERROR: Command too long")
                    );
                }
            }
        }
    }
}
