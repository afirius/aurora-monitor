"""USB watchdog regression tests, without opening a physical device."""
import time
import unittest
from unittest.mock import patch

import serial
from PIL import Image

from display import DisplayWorker, DeviceUnavailable
from usb_process import SerialProcess


def _hang(pipe):
    pipe.recv()
    time.sleep(60)


class WatchdogTests(unittest.TestCase):
    def test_blocked_driver_is_terminated(self):
        with patch("usb_process._serve", _hang):
            worker = SerialProcess()
        try:
            with self.assertRaises(serial.SerialTimeoutException):
                worker.call("flush", timeout=0.3)
            self.assertTrue(worker.pipe.closed)
        finally:
            worker.close(force=True)

    def test_child_reports_missing_port(self):
        worker = SerialProcess()
        try:
            with self.assertRaises(DeviceUnavailable):
                worker.call("open", "COM9999999", timeout=10)
        finally:
            worker.close()

    def test_stalled_flush_reconnects_with_full_frame(self):
        attempts = []

        class Port:
            def __init__(self):
                attempts.append(self)
                self.sent = 0
                self.closed = False

            def call(self, *args, **kwargs):
                return "COM3"

            def write(self, data):
                self.sent += len(data)
                return len(data)

            def read(self, size):
                return b""

            def reset_input_buffer(self):
                pass

            def flush(self):
                if len(attempts) == 1:
                    raise serial.SerialTimeoutException("flush")

            def close(self):
                self.closed = True

        with patch("display.SerialProcess", Port):
            screen = DisplayWorker(isolated=True, reset_on_connect=False)
            screen.start()
            try:
                screen.submit(Image.new("RGB", (480, 320)))
                deadline = time.monotonic() + 4
                while not screen.status["frames"] and time.monotonic() < deadline:
                    time.sleep(0.02)
                self.assertEqual(screen.status["last_frame_bytes"], 307206)
                self.assertEqual(len(attempts), 2)
                self.assertTrue(attempts[0].closed)
            finally:
                screen.stop()
                screen.wait_closed()
