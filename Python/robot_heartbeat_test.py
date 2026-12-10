
import serial
import time

PORT = "COM3"
BAUD_RATE = 115200

SEND_INTERVAL = 0.1
SEND_DURATION = 3.0
PAUSE_DURATION = 2.0


def receive_responses(ser):
    while ser.in_waiting > 0:
        response = ser.readline().decode(
            "utf-8", errors="replace"
        ).strip()

        if response:
            print("RX:", response)


def send_command(ser, command):
    message = command + "\n"
    ser.write(message.encode("utf-8"))
    print("TX:", command)


with serial.Serial(
    PORT, BAUD_RATE,
    timeout=0.05,
    write_timeout=1
) as ser:

    time.sleep(3)
    ser.reset_input_buffer()

    print("Heartbeat Test Ready")

    try:
        # ==========================
        # TEST 1: Periodic transmission
        # ==========================
        print("\nTEST 1: Continuous FORWARD")

        start_time = time.monotonic()
        next_send_time = start_time

        while time.monotonic() - start_time < SEND_DURATION:

            now = time.monotonic()

            if now >= next_send_time:
                send_command(ser, "FORWARD")
                next_send_time = now + SEND_INTERVAL

            receive_responses(ser)
            time.sleep(0.001)

        # ==========================
        # TEST 2: Communication loss
        # ==========================
        print("\nTEST 2: Stop transmission")

        pause_start = time.monotonic()

        while time.monotonic() - pause_start < PAUSE_DURATION:

            receive_responses(ser)
            time.sleep(0.01)

        # ==========================
        # TEST 3: Recovery
        # ==========================
        print("\nTEST 3: Resume communication")

        send_command(ser, "STOP")
        time.sleep(0.2)
        receive_responses(ser)

    finally:
        send_command(ser, "STOP")

print("\nHeartbeat Test Finished")
print("Serial connection closed")
