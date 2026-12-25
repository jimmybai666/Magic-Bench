import fcntl
import json
from contextlib import contextmanager

from .tasks import IDS


def load(path):
    return json.loads(path.read_text()) if path.is_file() else {}


@contextmanager
def lock(root):
    with (root / ".lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def manifest(root):
    data = load(root / "manifest.json")
    if (
        not data
        or data["mode"] not in ("live", "mock")
        or not data["tasks"]
        or not set(data["tasks"]) <= set(IDS)
    ):
        raise ValueError("Invalid run manifest")
    return data


def requests(root, number):
    return sorted(
        (root / "attempts" / number).glob("*/output/request-*.json")
    ) + sorted((root / "results" / number).glob("request-*.json"))


def balance(root):
    return sum(
        load(p)["charged_units"]
        for number in manifest(root)["tasks"]
        for p in requests(root, number)
    )
