"""Keep blocking Windows USB driver calls outside the UI and display worker."""
import logging
import multiprocessing

import serial


def _serve(pipe):
    from display import _select_port, _BAUD, DeviceUnavailable
    port = None
    try:
        while True:
            action, arg = pipe.recv()
            try:
                if action == "open":
                    result = _select_port(arg)
                    port = serial.Serial(result, _BAUD, timeout=1, write_timeout=1, rtscts=True)
                elif action == "present":
                    result = _select_port(arg)
                elif action == "write":
                    result = port.write(arg)
                elif action == "read":
                    result = port.read(arg)
                elif action == "reset":
                    result = port.reset_input_buffer()
                elif action == "flush":
                    result = port.flush()
                elif action == "close":
                    return
                else:
                    raise ValueError(action)
                pipe.send(("ok", result))
            except Exception as exc:
                kind = ("missing" if isinstance(exc, DeviceUnavailable) else
                        "timeout" if isinstance(exc, serial.SerialTimeoutException) else "error")
                pipe.send((kind, str(exc)))
                return
    except (EOFError, OSError):
        pass
    finally:
        if port is not None:
            port.close()
        pipe.close()


class SerialProcess:
    def __init__(self):
        ctx = multiprocessing.get_context("spawn")
        self.pipe, child = ctx.Pipe()
        self.process = ctx.Process(target=_serve, args=(child,), daemon=True)
        try:
            self.process.start()
        finally:
            child.close()

    def call(self, action, arg=None, timeout=4):
        from display import DeviceUnavailable
        try:
            self.pipe.send((action, arg))
            if not self.pipe.poll(timeout):
                logging.warning("USB: нет ответа на %s за %s с, перезапуск", action, timeout)
                self.close(force=True)
                raise serial.SerialTimeoutException(action)
            kind, result = self.pipe.recv()
        except EOFError as exc:
            raise serial.SerialException("Процесс USB завершился") from exc
        if kind == "missing":
            raise DeviceUnavailable(result)
        if kind == "timeout":
            raise serial.SerialTimeoutException(result)
        if kind != "ok":
            raise serial.SerialException(result)
        return result

    def write(self, data):
        return self.call("write", bytes(data))

    def read(self, size):
        return self.call("read", size)

    def reset_input_buffer(self):
        self.call("reset")

    def flush(self):
        self.call("flush")

    def close(self, force=False):
        if self.pipe.closed:
            return
        if not force:
            try:
                self.pipe.send(("close", None))
            except OSError:
                pass
        self.pipe.close()
        self.process.join(0 if force else 1)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(1)
        if not self.process.is_alive():
            self.process.close()
