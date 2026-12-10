
import serial
import time

PORT = "COM3"
BAUD_RATE = 115200

with serial.Serial(PORT, BAUD_RATE, timeout=1) as ser:

    # ESP32の起動を待つ
    time.sleep(3)

    # 起動時の受信データを消去
    ser.reset_input_buffer()

    print("Robot Serial Test Ready")
    print("Commands:")
    print("STOP, FORWARD, BACKWARD")
    print("TURN_LEFT, TURN_RIGHT")
    print("q: Quit")

    try:
        while True:

            command = input("Command: ").strip().upper()

            if command == "Q":
                break

            if not command:
                continue

            # ESP32にコマンドを送信
            message = command + "\n"
            ser.write(message.encode("utf-8"))

            print("TX:", command)

            # ESP32からの返信を受信
            response = ser.readline().decode(
                "utf-8", errors="replace"
            ).strip()

            if response:
                print("RX:", response)
            else:
                print("RX: Timeout")

    finally:
        ser.write(b"STOP\n")
        print("TX: STOP")

print("Serial connection closed")
