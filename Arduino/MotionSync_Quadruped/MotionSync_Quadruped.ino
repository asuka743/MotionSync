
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
const int HARD_MIN_US = 800;
const int HARD_MAX_US = 2300;

int moveTime = 400;
int stridePercent = 60;
int liftPercent = 50;
int pressPercent = 15;

int extraLiftLF = 0;
int extraStrideLF = 100;

bool diagonalMode = true;

// =====================================
// チャンネル番号
// 順番：LF, LR, RF, RR
// =====================================

const int V_CH[4] = {2, 3, 14, 15};
const int H_CH[4] = {6, 7, 10, 11};


// =====================================
// 垂直サーボの設定
// =====================================

int V_UP[4]     = {2000, 1000, 1000, 1850};
int V_CENTER[4] = {1660, 1500, 1550, 1400};
int V_DOWN[4]   = {1000, 2000, 1850, 1300};

const bool V_POSITIVE_UP[4] = {
    true, false, false, true
};


// =====================================
// 水平サーボの設定
// =====================================

// 水平サーボの設定
// 順番：LF, LR, RF, RR
// CH：    6,  7, 10, 11

int H_FRONT[4]  = {2200, 1800, 800, 700};
int H_CENTER[4] = {1700, 1300, 1250, 1300};
int H_BACK[4]   = {1300, 800, 2000, 1900};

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
bool remoteArmed = false;
int remoteDirection = 0; // 1 forward, -1 backward
unsigned long lastHeartbeat = 0;
const unsigned long HEARTBEAT_TIMEOUT = 500;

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
    remoteArmed = false;
    remoteDirection = 0;

    for (int ch = 0; ch < 16; ch++)
    {
        pwm.setPWM(ch, 0, 4096);
    }

    Serial.println(F("STOP"));
}


// =====================================
// 動作中の停止確認
// =====================================

// Dedicated MotionSync protocol, newline-delimited ASCII.
void remoteStop()
{
    if (walking || remoteArmed) stopAll();
    remoteArmed = false;
    remoteDirection = 0;
}

void handleRemote(const char* cmd)
{
    if (strcmp(cmd, "STOP") == 0 || strcmp(cmd, "s") == 0)
    {
        remoteStop();
        Serial.println(F("ACK STOP"));
        return;
    }
    if (strcmp(cmd, "ARM") == 0)
    {
        if (walking || remoteDirection != 0)
        {
            remoteStop();
            Serial.println(F("ACK STOP"));
            return;
        }
        remoteArmed = true;
        lastHeartbeat = millis();
        Serial.println(F("ACK ARM"));
        return;
    }
    if (!remoteArmed)
    {
        Serial.println(F("ACK DISARMED"));
        return;
    }
    if (strcmp(cmd, "READY") == 0 && !walking && remoteDirection == 0)
    {
        lastHeartbeat = millis();
        Serial.println(F("ACK READY"));
        return;
    }
    int direction = 0;
    if (strcmp(cmd, "FORWARD") == 0) direction = 1;
    if (strcmp(cmd, "BACKWARD") == 0) direction = -1;
    if (direction == 0 || (remoteDirection != 0 && direction != remoteDirection))
    {
        remoteStop();
        Serial.println(F("ACK STOP"));
        return;
    }
    remoteDirection = direction;
    lastHeartbeat = millis();
    if (direction == 1) Serial.println(F("ACK FORWARD"));
    else Serial.println(F("ACK BACKWARD"));
}

void pollRemote()
{
    if (remoteArmed && millis() - lastHeartbeat >= HEARTBEAT_TIMEOUT)
    {
        remoteStop();
        inputLength = 0;
        overflow = false;
        // Discard any stale bytes already queued at timeout.
        while (Serial.available()) Serial.read();
        Serial.println(F("ACK TIMEOUT"));
        return;
    }
    // Bound work per poll to avoid starving the motion loop.
    for (int n = 0; n < 64 && Serial.available(); ++n)
    {
        char c = Serial.read();
        if (c == '\r') continue;
        if (c == '\n')
        {
            if (!overflow && inputLength > 0)
            {
                input[inputLength] = '\0';
                handleRemote(input);
            }
            inputLength = 0;
            overflow = false;
        }
        else if (!overflow)
        {
            if (inputLength < sizeof(input) - 1) input[inputLength++] = c;
            else
            {
                overflow = true;
                remoteStop();
                Serial.println(F("ACK STOP"));
            }
        }
        if (remoteArmed && millis() - lastHeartbeat >= HEARTBEAT_TIMEOUT)
        {
            remoteStop();
            Serial.println(F("ACK TIMEOUT"));
            inputLength = 0;
            overflow = false;
            while (Serial.available()) Serial.read();
            return;
        }
    }
}

bool checkStop()
{
    pollRemote();
    return !walking || !remoteArmed;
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
    int target = interpolate(
        V_CENTER[leg],
        V_UP[leg],
        liftPercent / 100.0f
    );

    // 左前脚（CH2）の持ち上げ量を追加
    if (leg == 0)
    {
        target += extraLiftLF;

        // 設定済みのUP位置を超えない
        target = min(target, V_UP[leg]);
    }

    return target;
}



int getDown(int leg)
{
    return interpolate(
        V_CENTER[leg],
        V_DOWN[leg],
        pressPercent / 100.0f
    );
}



int getFront(int leg)
{
    int target = interpolate(
        H_CENTER[leg],
        H_FRONT[leg],
        stridePercent / 100.0f
    );

    // 左前脚の前進方向の移動量を追加
    if (leg == 0)
    {
        target += extraStrideLF;
        target = min(target, H_FRONT[leg]);
    }

    return target;
}

int getBack(int leg)
{
    int target = interpolate(
        H_CENTER[leg],
        H_BACK[leg],
        stridePercent / 100.0f
    );

    // 左前脚の後進方向の移動量を追加
    if (leg == 0)
    {
        target -= extraStrideLF;
        target = max(target, H_BACK[leg]);
    }

    return target;
}



// =====================================
// 現在の指令値を出力
// =====================================


bool writeAll()
{
    for (int i = 0; i < LEG_COUNT; i++)
    {
        if (currentV[i] < HARD_MIN_US || currentV[i] > HARD_MAX_US ||
            currentH[i] < HARD_MIN_US || currentH[i] > HARD_MAX_US)
        {
            stopAll();
            Serial.println(F("ERROR: Unsafe PWM"));
            return false;
        }
    }
    for (int i = 0; i < LEG_COUNT; i++)
    {
        pwm.writeMicroseconds(V_CH[i], currentV[i]);
        pwm.writeMicroseconds(H_CH[i], currentH[i]);
    }
    return true;
}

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

        if (!writeAll()) return false;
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

    if (!moveSmooth(targetV, targetH, moveTime))
    {
        return false;
    }

    // STEP 2：脚を前方・後方に出す
    if (forward)
    {
        targetH[leg] = getFront(leg);
    }
    else
    {
        targetH[leg] = getBack(leg);
    }

    if (!moveSmooth(targetV, targetH, moveTime))
    {
        return false;
    }

    // STEP 3：CENTERより下まで脚を下ろす
    // 地面への押し付け
    targetV[leg] = getDown(leg);

    if (!moveSmooth(targetV, targetH, moveTime))
    {
        return false;
    }

    Serial.println(F("Ground press"));

    // STEP 4：地面を押し付けた状態で蹴る
    targetH[leg] = H_CENTER[leg];

    if (!moveSmooth(targetV, targetH, moveTime))
    {
        return false;
    }

    // STEP 5：垂直方向を初期位置に戻す
    targetV[leg] = V_CENTER[leg];

    if (!moveSmooth(targetV, targetH, moveTime))
    {
        return false;
    }

    Serial.print(LEG_NAME[leg]);
    Serial.println(F(" returned to CENTER"));

    return true;
}


bool walkPair(int legA, int legB, bool forward)
{
    int targetV[4];
    int targetH[4];

    // 他の脚の位置を維持
    for (int i = 0; i < LEG_COUNT; i++)
    {
        targetV[i] = currentV[i];
        targetH[i] = currentH[i];
    }

    Serial.print(F("Moving pair: "));
    Serial.print(LEG_NAME[legA]);
    Serial.print(F(" + "));
    Serial.println(LEG_NAME[legB]);

    // STEP 1：対角2脚を同時に持ち上げる
    targetV[legA] = getUp(legA);
    targetV[legB] = getUp(legB);

    if (!moveSmooth(targetV, targetH, moveTime))
    {
        return false;
    }

    // STEP 2：対角2脚を同時に前後へ出す
    if (forward)
    {
        targetH[legA] = getFront(legA);
        targetH[legB] = getFront(legB);
    }
    else
    {
        targetH[legA] = getBack(legA);
        targetH[legB] = getBack(legB);
    }

    if (!moveSmooth(targetV, targetH, moveTime))
    {
        return false;
    }

    // STEP 3：2脚を下ろして地面へ押し付ける
    targetV[legA] = getDown(legA);
    targetV[legB] = getDown(legB);

    if (!moveSmooth(targetV, targetH, moveTime))
    {
        return false;
    }

    Serial.println(F("Pair ground press"));

    // STEP 4：2脚で地面を蹴る
    targetH[legA] = H_CENTER[legA];
    targetH[legB] = H_CENTER[legB];

    if (!moveSmooth(targetV, targetH, moveTime))
    {
        return false;
    }

    // STEP 5：垂直方向をCENTERに戻す
    targetV[legA] = V_CENTER[legA];
    targetV[legB] = V_CENTER[legB];

    if (!moveSmooth(targetV, targetH, moveTime))
    {
        return false;
    }

    Serial.println(F("Pair returned to CENTER"));

    return true;
}



// =====================================
// 4脚の歩行
// =====================================


bool walkCycle(bool forward)
{
    if (diagonalMode)
    {
        // グループA：LF + RR
        if (!walking || checkStop())
        {
            return false;
        }

        if (!walkPair(0, 3, forward))
        {
            return false;
        }

        // グループB：RF + LR
        if (!walking || checkStop())
        {
            return false;
        }

        if (!walkPair(2, 1, forward))
        {
            return false;
        }
    }
    else
    {
        // 従来の1脚ずつの歩行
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
    }

    Serial.println(F("Cycle complete"));

    return true;
}



// =====================================
// 垂直サーボの設定表示
// =====================================

bool validateWalkingTargets()
{
    for (int i = 0; i < LEG_COUNT; i++)
    {
        int targets[] = {
            V_CENTER[i],
            getUp(i),
            getDown(i),
            H_CENTER[i],
            getFront(i),
            getBack(i)
        };

        for (int j = 0; j < 6; j++)
        {
            if (targets[j] < HARD_MIN_US ||
                targets[j] > HARD_MAX_US)
            {
                Serial.print(F("ERROR: Unsafe target: "));
                Serial.println(LEG_NAME[i]);

                return false;
            }
        }
    }

    return true;
}



void startWalking(bool forward)
{
    if (!validateWalkingTargets())
    {
        stopAll();
        return;
    }

    // ここから下は既存の連続歩行処理
    if (forward)
    {
        Serial.println(F("CONTINUOUS FORWARD"));
    }
    else
    {
        Serial.println(F("CONTINUOUS BACKWARD"));
    }

    walking = true;

    // 歩行開始時のみ初期姿勢へ移動
    if (!homePosition())
    {
        stopAll();
        return;
    }

    unsigned long cycleCount = 0;

    // 停止指令が来るまで歩行を繰り返す
    while (walking)
    {
        if (checkStop())
        {
            break;
        }

        if (!walkCycle(forward))
        {
            break;
        }

        cycleCount++;

        Serial.print(F("Completed cycles: "));
        Serial.println(cycleCount);
    }

    stopAll();
}



// =====================================
// コマンド処理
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
        F("MotionSync Quadruped Ready - DISARMED")
    );

    Serial.println(F("MotionSync remote: ARM / READY / FORWARD / BACKWARD / STOP"));
}


// =====================================
// メインループ
// =====================================

void loop()
{
    pollRemote();
    if (remoteArmed && remoteDirection != 0)
    {
        startWalking(remoteDirection == 1);
    }
}
