
#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>
#include <string.h>
#include <stdlib.h>

Adafruit_PWMServoDriver pwm(0x40);

const int SERVO_COUNT = 8;
const int SERVO_HZ = 50;

const int HARD_MIN_US = 1000;
const int HARD_MAX_US = 2000;

const unsigned long ACTIVE_MS = 800;

int stepUs = 25;

// =====================================
// 各サーボの設定
// =====================================

struct ServoConfig
{
    int channel;
    const char* name;
    char axis;

    int centerUs;
    int minUs;
    int maxUs;
    int currentUs;
};

ServoConfig servos[SERVO_COUNT] = {

    // 垂直サーボ
    {2,  "LF_V", 'V', 1550, 1500, 1600, 1550},
    {3,  "LR_V", 'V', 1550, 1500, 1600, 1550},
    {14, "RF_V", 'V', 1550, 1500, 1600, 1550},
    {15, "RR_V", 'V', 1550, 1500, 1600, 1550},

    // 水平サーボ
    {6,  "LF_H", 'H', 1500, 1400, 1600, 1500},
    {7,  "LR_H", 'H', 1500, 1400, 1600, 1500},
    {10, "RF_H", 'H', 1500, 1400, 1600, 1500},
    {11, "RR_H", 'H', 1500, 1400, 1600, 1500}
};

int selected = 0;

bool enabled = false;
unsigned long lastMoveTime = 0;

char input[64];
uint8_t inputLength = 0;
bool inputOverflow = false;


// =====================================
// PWM停止
// =====================================

void disableAll()
{
    for (int ch = 0; ch < 16; ch++)
    {
        pwm.setPWM(ch, 0, 4096);
    }

    enabled = false;
}


// =====================================
// PWM自動停止
// =====================================

void checkTimeout()
{
    if (enabled &&
        millis() - lastMoveTime >= ACTIVE_MS)
    {
        disableAll();

        Serial.println(F("PWM auto disabled"));
    }
}


// =====================================
// サーボ設定の表示
// =====================================

void showServo(int index)
{
    ServoConfig &s = servos[index];

    Serial.print(F("CH"));
    Serial.print(s.channel);
    Serial.print(F(" ("));
    Serial.print(s.name);
    Serial.println(F(")"));

    Serial.print(F("Center : "));
    Serial.println(s.centerUs);

    Serial.print(s.axis);
    Serial.print(F("_MIN  : "));
    Serial.println(s.minUs);

    Serial.print(s.axis);
    Serial.print(F("_MAX  : "));
    Serial.println(s.maxUs);

    Serial.print(F("Target : "));
    Serial.println(s.currentUs);

    Serial.print(F("Step   : "));
    Serial.println(stepUs);

    Serial.println(F("--------------------"));
}


void showAll()
{
    Serial.println(F("All Servo Settings"));

    for (int i = 0; i < SERVO_COUNT; i++)
    {
        showServo(i);
    }
}


// =====================================
// チャンネル選択
// =====================================

void selectChannel(int channel)
{
    disableAll();

    for (int i = 0; i < SERVO_COUNT; i++)
    {
        if (servos[i].channel == channel)
        {
            selected = i;

            Serial.println(F("Servo selected"));

            showServo(selected);
            return;
        }
    }

    Serial.println(F("ERROR: Invalid channel"));
}


// =====================================
// 選択中のサーボを動かす
// =====================================

void moveServo()
{
    ServoConfig &s = servos[selected];

    disableAll();

    s.currentUs = constrain(
        s.currentUs,
        s.minUs,
        s.maxUs
    );

    pwm.writeMicroseconds(
        s.channel,
        s.currentUs
    );

    enabled = true;
    lastMoveTime = millis();

    Serial.print(F("CH"));
    Serial.print(s.channel);
    Serial.print(F(" ("));
    Serial.print(s.name);
    Serial.print(F("): "));
    Serial.print(s.currentUs);
    Serial.println(F(" us"));
}


// =====================================
// 最小値の変更
// =====================================

void changeMin(int value, char axis)
{
    ServoConfig &s = servos[selected];

    if (s.axis != axis)
    {
        Serial.println(F("ERROR: Wrong axis"));
        return;
    }

    if (value < HARD_MIN_US ||
        value > s.centerUs)
    {
        Serial.println(F("ERROR: Invalid minimum"));
        return;
    }

    disableAll();

    s.minUs = value;

    s.currentUs = constrain(
        s.currentUs,
        s.minUs,
        s.maxUs
    );

    Serial.println(F("Minimum updated"));

    showServo(selected);
}


// =====================================
// 最大値の変更
// =====================================

void changeMax(int value, char axis)
{
    ServoConfig &s = servos[selected];

    if (s.axis != axis)
    {
        Serial.println(F("ERROR: Wrong axis"));
        return;
    }

    if (value > HARD_MAX_US ||
        value < s.centerUs)
    {
        Serial.println(F("ERROR: Invalid maximum"));
        return;
    }

    disableAll();

    s.maxUs = value;

    s.currentUs = constrain(
        s.currentUs,
        s.minUs,
        s.maxUs
    );

    Serial.println(F("Maximum updated"));

    showServo(selected);
}


// =====================================
// 通常位置の変更
// =====================================

void changeCenter(int value)
{
    ServoConfig &s = servos[selected];

    if (value < s.minUs ||
        value > s.maxUs)
    {
        Serial.println(F("ERROR: Invalid center"));
        return;
    }

    disableAll();

    s.centerUs = value;
    s.currentUs = value;

    Serial.println(F("Center updated"));

    showServo(selected);
}


// =====================================
// コマンド一覧
// =====================================

void showHelp()
{
    Serial.println(F("Commands:"));

    Serial.println(F("ch 2     : Select channel"));

    Serial.println(F("vmax 1650: Vertical max"));
    Serial.println(F("vmin 1400: Vertical min"));

    Serial.println(F("hmax 1650: Horizontal max"));
    Serial.println(F("hmin 1400: Horizontal min"));

    Serial.println(F("center 1550: Set center"));
    Serial.println(F("step 25    : Set step"));

    Serial.println(F("c: Move to center"));
    Serial.println(F("a: Decrease pulse"));
    Serial.println(F("d: Increase pulse"));
    Serial.println(F("s: Disable all PWM"));

    Serial.println(F("show: Current settings"));
    Serial.println(F("list: All settings"));
    Serial.println(F("help: Command list"));
}


// =====================================
// 数値の読み取り
// =====================================

bool parseValue(const char* text, int &value)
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
        if (text[i] < '0' ||
            text[i] > '9')
        {
            return false;
        }
    }

    value = atoi(text);

    return true;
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
        disableAll();

        Serial.println(F("ERROR: Invalid command"));
        return;
    }

    ServoConfig &s = servos[selected];


    // 数値なしのコマンド

    if (arg == NULL)
    {
        if (strcmp(key, "c") == 0)
        {
            s.currentUs = s.centerUs;
            moveServo();
        }

        else if (strcmp(key, "a") == 0)
        {
            s.currentUs = max(
                s.currentUs - stepUs,
                s.minUs
            );

            moveServo();
        }

        else if (strcmp(key, "d") == 0)
        {
            s.currentUs = min(
                s.currentUs + stepUs,
                s.maxUs
            );

            moveServo();
        }

        else if (strcmp(key, "s") == 0 ||
                 strcmp(key, "stop") == 0)
        {
            disableAll();

            Serial.println(F("PWM disabled"));
        }

        else if (strcmp(key, "show") == 0)
        {
            disableAll();
            showServo(selected);
        }

        else if (strcmp(key, "list") == 0)
        {
            disableAll();
            showAll();
        }

        else if (strcmp(key, "help") == 0)
        {
            disableAll();
            showHelp();
        }

        else
        {
            disableAll();

            Serial.println(F("ERROR: Unknown command"));
        }

        return;
    }


    // 数値付きのコマンド

    disableAll();

    int value = 0;

    if (!parseValue(arg, value))
    {
        Serial.println(F("ERROR: Invalid number"));
        return;
    }

    if (strcmp(key, "ch") == 0)
    {
        selectChannel(value);
    }

    else if (strcmp(key, "vmin") == 0)
    {
        changeMin(value, 'V');
    }

    else if (strcmp(key, "vmax") == 0)
    {
        changeMax(value, 'V');
    }

    else if (strcmp(key, "hmin") == 0)
    {
        changeMin(value, 'H');
    }

    else if (strcmp(key, "hmax") == 0)
    {
        changeMax(value, 'H');
    }

    else if (strcmp(key, "center") == 0)
    {
        changeCenter(value);
    }

    else if (strcmp(key, "step") == 0)
    {
        if (value >= 1 && value <= 100)
        {
            stepUs = value;

            Serial.print(F("Step updated: "));
            Serial.print(stepUs);
            Serial.println(F(" us"));
        }
        else
        {
            Serial.println(F("ERROR: Invalid step"));
        }
    }

    else
    {
        Serial.println(F("ERROR: Unknown command"));
    }
}


// =====================================
// 初期化
// =====================================

void setup()
{
    Serial.begin(115200);

    // Arduino UnoのI2C通信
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

    disableAll();

    pwm.setOscillatorFrequency(27000000UL);
    pwm.setPWMFreq(SERVO_HZ);

    disableAll();

    Serial.println(
        F("All Servo Calibration - Arduino UNO Ready")
    );

    showHelp();
    showServo(selected);
}


// =====================================
// メインループ
// =====================================

void loop()
{
    checkTimeout();

    while (Serial.available() > 0)
    {
        checkTimeout();

        char received = Serial.read();

        if (received == '\n')
        {
            if (!inputOverflow)
            {
                input[inputLength] = '\0';

                processCommand(input);
            }
            else
            {
                Serial.println(
                    F("ERROR: Command too long")
                );
            }

            inputLength = 0;
            inputOverflow = false;
        }

        else if (received != '\r')
        {
            if (!inputOverflow)
            {
                if (inputLength < sizeof(input) - 1)
                {
                    input[inputLength++] = received;
                }
                else
                {
                    disableAll();

                    inputLength = 0;
                    inputOverflow = true;
                }
            }
        }
    }

    checkTimeout();
}
