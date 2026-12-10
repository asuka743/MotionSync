
const unsigned long TIMEOUT_MS = 500;

String receivedCommand = "";
String currentCommand = "STOP";

unsigned long lastReceivedTime = 0;


// 有効なコマンドか判定
bool isValidCommand(String command)
{
    return command == "STOP" ||
           command == "FORWARD" ||
           command == "BACKWARD" ||
           command == "TURN_LEFT" ||
           command == "TURN_RIGHT";
}


// コマンド処理
void processCommand(String command)
{
    command.trim();

    if (isValidCommand(command))
    {
        currentCommand = command;
        lastReceivedTime = millis();

        Serial.print("ACK: ");
        Serial.println(currentCommand);
    }
    else
    {
        currentCommand = "STOP";

        Serial.println("ERROR: UNKNOWN COMMAND");
        Serial.println("STATE: STOP");
    }
}


// 初期化
void setup()
{
    Serial.begin(115200);

    Serial.println("MotionSync Receiver V2 Ready");
    Serial.println("STATE: STOP");
}


// メインループ
void loop()
{
    while (Serial.available() > 0)
    {
        char received = Serial.read();

        if (received == '\n')
        {
            processCommand(receivedCommand);
            receivedCommand = "";
        }
        else if (received != '\r')
        {
            receivedCommand += received;
        }
    }

    // 通信タイムアウト
    if (currentCommand != "STOP" &&
        millis() - lastReceivedTime >= TIMEOUT_MS)
    {
        currentCommand = "STOP";

        Serial.println("TIMEOUT: STOP");
    }
}
