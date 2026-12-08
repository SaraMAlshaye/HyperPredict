
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
import threading
import time

from iot.sensor_protocol import ParseResult, SensorReading, parse_line

DEFAULT_BAUDRATE = 115200
STALE_AFTER_S = 5.0
CONNECT_TIMEOUT_S = 10.0

class SensorStatus(Enum):
    NOT_CONFIGURED = "No device configured"
    UNAVAILABLE = "Cannot connect"
    WAITING = "Connected, waiting for data"
    NO_DATA = "Connected, but no valid data received"
    LIVE = "Receiving readings"
    STALE = "Readings stopped"
    DEVICE_ERROR = "Device reported an error"
    DISCONNECTED = "Disconnected"

    @property
    def is_live(self) -> bool:
        return self is SensorStatus.LIVE

@dataclass(frozen=True)
class SensorSnapshot:
    status: SensorStatus
    detail: str
    reading: SensorReading | None
    last_message_at: datetime | None
    last_error: str | None
    port: str | None = None

class NoDeviceSource:
    port = None

    def snapshot(self) -> SensorSnapshot:
        return SensorSnapshot(
            SensorStatus.NOT_CONFIGURED,
            "Hardware not connected.",
            None, None, None
        )

    def close(self) -> None:
        pass

def _default_serial_factory(port: str, baudrate: int):
    try:
        import serial
    except ImportError as exc:
        raise RuntimeError(
            "pyserial is not installed (pip install pyserial)"
        ) from exc

    return serial.Serial(
        port, baudrate=baudrate, timeout=1
    )

class SerialSensorSource:

    def __init__(
        self, port: str,
        baudrate: int = DEFAULT_BAUDRATE,
        serial_factory=None,
        clock=time.monotonic,
        stale_after_s: float = STALE_AFTER_S,
        connect_timeout_s: float = CONNECT_TIMEOUT_S
    ):
        self.port = port
        self.baudrate = baudrate
        self._factory = serial_factory or _default_serial_factory
        self._clock = clock
        self._stale_after = stale_after_s
        self._connect_timeout = connect_timeout_s
        self._lock = threading.Lock()
        self._conn = None
        self._thread = None
        self._stop = threading.Event()
        self._opened_at = None
        self._open_error = None
        self._disconnected = None
        self._reading = None
        self._reading_clock = None
        self._last_message_at = None
        self._last_error = None
        self._device_status = None
        self._measurement_state = None

    def open(self) -> bool:
        try:
            conn = self._factory(
                self.port, self.baudrate
            )
        except Exception as exc:
            with self._lock:
                self._open_error = str(exc) or exc.__class__.__name__
            return False

        with self._lock:
            self._conn = conn
            self._opened_at = self._clock()
            self._open_error = None

        return True

    def start(self) -> bool:
        if not self.open():
            return False

        self._thread = threading.Thread(
            target=self._run,
            name="sensor-reader",
            daemon=True
        )
        self._thread.start()
        return True

    def _run(self) -> None:
        while not self._stop.is_set() and self.poll_once():
            pass

    def poll_once(self) -> bool:
        with self._lock:
            conn = self._conn

        if conn is None:
            return False

        try:
            line = conn.readline()
        except Exception as exc:
            self._mark_disconnected(
                f"read failed: {exc}"
            )
            return False

        if line:
            self.handle_line(line)

        return True

    def handle_line(self, line) -> ParseResult:
        result = parse_line(
            line, datetime.now(timezone.utc)
        )

        if result.ignored:
            return result

        with self._lock:
            self._last_message_at = datetime.now(timezone.utc)

            if result.error:
                self._last_error = result.error

            elif result.device_status:
                msg = result.device_status.message
                self._last_error = None

                if msg in (
                    "place_finger",
                    "measuring",
                    "retry_measurement"
                ):
                    self._device_status = None
                    self._measurement_state = msg

                    if msg in (
                        "measuring",
                        "retry_measurement"
                    ):
                        self._reading = None
                        self._reading_clock = None

                else:
                    self._device_status = result.device_status
                    self._measurement_state = None
                    self._reading = None
                    self._reading_clock = None

            elif result.reading:
                self._last_error = None
                self._device_status = None
                self._reading = result.reading
                self._reading_clock = self._clock()

                if result.reading.has_values:
                    self._measurement_state = "completed"
                else:
                    self._measurement_state = "retry_measurement"

        return result

    def _mark_disconnected(self, reason: str) -> None:
        with self._lock:
            self._disconnected = reason
            conn, self._conn = self._conn, None

        try:
            if conn is not None:
                conn.close()
        except Exception:
            pass

    def close(self) -> None:
        self._stop.set()
        self._mark_disconnected("closed by user")

        if self._thread is not None:
            self._thread.join(timeout=2)

    def snapshot(self) -> SensorSnapshot:
        with self._lock:
            now = self._clock()

            args = (
                self._reading,
                self._last_message_at,
                self._last_error,
                self.port
            )

            if self._open_error:
                return SensorSnapshot(
                    SensorStatus.UNAVAILABLE,
                    self._open_error,
                    None, None,
                    self._open_error,
                    self.port
                )

            if self._disconnected:
                return SensorSnapshot(
                    SensorStatus.DISCONNECTED,
                    self._disconnected,
                    *args
                )

            if self._conn is None:
                return SensorSnapshot(
                    SensorStatus.NOT_CONFIGURED,
                    "Port not opened.",
                    *args
                )

            if self._device_status:
                return SensorSnapshot(
                    SensorStatus.DEVICE_ERROR,
                    self._device_status.message,
                    *args
                )

            if self._measurement_state == "measuring":
                return SensorSnapshot(
                    SensorStatus.WAITING,
                    "Measuring... Keep your finger still.",
                    *args
                )

            if self._measurement_state == "retry_measurement":
                return SensorSnapshot(
                    SensorStatus.NO_DATA,
                    "Please remove your finger and try again.",
                    *args
                )

            if self._reading is not None and self._reading.has_values:
                return SensorSnapshot(
                    SensorStatus.LIVE,
                    "Measurement completed. Last recorded result.",
                    *args
                )

            if self._measurement_state == "place_finger":
                return SensorSnapshot(
                    SensorStatus.WAITING,
                    "Place your finger on the sensor.",
                    *args
                )

            if self._reading is None:
                waited = now - self._opened_at

                if waited < self._connect_timeout:
                    return SensorSnapshot(
                        SensorStatus.WAITING,
                        "Waiting for sensor.",
                        *args
                    )

                return SensorSnapshot(
                    SensorStatus.NO_DATA,
                    self._last_error or "No valid data received.",
                    *args
                )

            return SensorSnapshot(
                SensorStatus.WAITING,
                "Waiting for a valid measurement.",
                *args
            )