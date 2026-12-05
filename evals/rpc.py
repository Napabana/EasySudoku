"""Synchronous, bounded JSON-RPC over STDIO for local preflight only."""

import json
import queue
import subprocess
import tempfile
import threading
import time
from contextlib import contextmanager


@contextmanager
def client(command, cwd, env=None):
    with (
        tempfile.TemporaryFile(mode="w+", encoding="utf8") as err,
        subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=err,
            text=True,
            encoding="utf8",
        ) as proc,
    ):
        messages = queue.Queue()

        def pump():
            for line in proc.stdout:
                messages.put(line)
            messages.put(None)

        reader = threading.Thread(target=pump, daemon=True)
        reader.start()

        def send(method, params, req_id=None):
            request = {"jsonrpc": "2.0", "method": method, "params": params}
            if req_id is not None:
                request["id"] = req_id
            proc.stdin.write(json.dumps(request) + "\n")
            proc.stdin.flush()
            if req_id is None:
                return None
            until = time.monotonic() + 40
            while time.monotonic() < until:
                try:
                    line = messages.get(timeout=max(0.01, until - time.monotonic()))
                except queue.Empty:
                    break
                if line is None:
                    err.seek(0)
                    raise RuntimeError("STDIO server exited: " + err.read()[-1200:])
                msg = json.loads(line)
                if msg.get("id") == req_id:
                    if "error" in msg:
                        raise RuntimeError(str(msg["error"]))
                    return msg["result"]
            raise RuntimeError(f"{method} timed out")

        try:
            yield send
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
            reader.join(timeout=3)
