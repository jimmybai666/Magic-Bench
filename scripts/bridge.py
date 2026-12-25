"""Forward requests via fixed Docker exec commands. Never mount a host queue."""

import json
import subprocess
import time

from . import gateway


class Bridge:
    def __init__(self, token, env, end):
        self.token, self.env, self.end = token, env, end
        self.cid = None

    def docker(self, *args, data=None):
        return subprocess.run(
            ["docker", *args],
            env=self.env,
            input=data,
            capture_output=True,
            timeout=max(0.1, min(20, self.end - time.monotonic())),
        )

    def poll(self, bus, out, n, key):
        if self.cid is None:
            ps = self.docker(
                "ps",
                "-q",
                "--no-trunc",
                "--filter",
                f"label=org.magicbench.trial={self.token}",
            )
            ps.check_returncode()
            if not ps.stdout.strip():
                return n
            (cid,) = ps.stdout.decode().split()
            info = self.docker("inspect", cid)
            if info.returncode:
                return n
            spec = json.loads(info.stdout)[0]
            host = spec["HostConfig"]
            binds = {m["Destination"]: m for m in spec["Mounts"] if m["Type"] == "bind"}
            gateway.check(
                host["NetworkMode"] == "none"
                and not host["Privileged"]
                and set(binds) == {"/opt/service.py", "/app/data/video.mp4"}
                and not any(m["RW"] for m in binds.values()),
                "unexpected sandbox mounts or network",
            )
            self.cid = cid
        # Exit during Harbor teardown is normal. The root-only spool cannot be edited by the agent.
        got = self.docker(
            "exec",
            "-u",
            "0",
            self.cid,
            "sh",
            "-c",
            "cd /run/mb-spool && test -f request && test ! -e reply && cat request",
        )
        if got.returncode or not got.stdout:
            return n
        (bus / "request").write_bytes(got.stdout)
        gateway.exchange(bus, out, n + 1, key, self.end)
        answer = bus / "reply"
        sent = self.docker(
            "exec",
            "-i",
            "-u",
            "0",
            self.cid,
            "sh",
            "-c",
            "cd /run/mb-spool && cat > pending && mv pending reply",
            data=answer.read_bytes(),
        )
        sent.check_returncode()
        answer.unlink()
        return n + 1
