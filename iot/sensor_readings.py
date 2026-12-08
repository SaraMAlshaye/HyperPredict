
import argparse
import sys
import time

from iot.sensor_source import (
    DEFAULT_BAUDRATE,
    NoDeviceSource,
    SerialSensorSource
)

def list_ports():
    from serial.tools import list_ports

    for port in list_ports.comports():
        print(f"{port.device}: {port.description}")

    return 0

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port")
    parser.add_argument("--baud", type=int,
                        default=DEFAULT_BAUDRATE)
    parser.add_argument("--seconds", type=float, default=0)
    parser.add_argument("--list-ports", action="store_true")
    args = parser.parse_args()

    if args.list_ports:
        return list_ports()

    if not args.port:
        print("No device configured.")
        return 0

    source = SerialSensorSource(args.port, args.baud)

    if not source.start():
        print(source.snapshot().detail)
        return 1

    last_reading = None
    start = time.monotonic()

    print("Place your finger on the sensor.")

    try:
        while True:
            if args.seconds > 0:
                if time.monotonic() - start >= args.seconds:
                    break

            snap = source.snapshot()

            if snap.status.name == "DISCONNECTED":
                print("Sensor disconnected.")
                break

            if snap.status.name == "DEVICE_ERROR":
                print(snap.detail)
                break

            reading = snap.reading

            if reading is not None:
                if (
                    reading.received_at != last_reading
                    and reading.finger_detected
                    and reading.heart_rate_bpm is not None
                    and reading.spo2_percent is not None
                ):
                    last_reading = reading.received_at

                    print("\n-------------------------")
                    print("Measurement completed")
                    print(f"Heart Rate: {reading.heart_rate_bpm:.0f} BPM")
                    print(f"SpO2: {reading.spo2_percent:.0f}%")
                    print("-------------------------")

            time.sleep(0.2)

    except KeyboardInterrupt:
        pass

    finally:
        source.close()

    return 0

if __name__ == "__main__":
    sys.exit(main())