from __future__ import annotations

import io
import os
import sys
import tarfile
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("IP_SALT", "test-salt")
os.environ.setdefault("ALLOWED_ORIGINS", "http://localhost:3000")
os.environ.pop("GITHUB_TOKEN", None)


def make_tarball(files: dict[str, str], top: str = "owner-repo-abc123") -> bytes:
    """Build a gzipped tarball in memory, shaped like GitHub's."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for path, text in files.items():
            data = text.encode("utf-8")
            info = tarfile.TarInfo(name=f"{top}/{path}")
            info.size = len(data)
            info.mtime = int(time.time())
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


@pytest.fixture
def tarball_factory():
    return make_tarball


SAMPLE_APP = '''\
from fastapi import FastAPI, HTTPException

app = FastAPI()


@app.post("/bookings")
async def create_booking(room_id: int, guest: str):
    """Book the last bed in a room."""
    beds = count_free_beds(room_id)
    if beds <= 0:
        raise HTTPException(status_code=409, detail="No beds left")
    record = {"room": room_id, "guest": guest}
    try:
        save_booking(record)
    except ValueError:
        raise HTTPException(status_code=400, detail="Bad booking")
    return record


def count_free_beds(room_id: int) -> int:
    total = 0
    for bed in load_beds(room_id):
        if bed["free"]:
            total += 1
    return total


def load_beds(room_id: int):
    rows = db.execute("SELECT id, free FROM beds WHERE room_id = ?", (room_id,))
    results = []
    for row in rows:
        results.append({"id": row[0], "free": row[1]})
    return results


def save_booking(record):
    if not record:
        raise ValueError("empty")
    db.execute("INSERT INTO bookings (room, guest) VALUES (?, ?)",
               (record["room"], record["guest"]))
    return True
'''

SAMPLE_UTILS = '''\
class Tree:
    def depth(self, node):
        if node is None:
            return 0
        left = self.depth(node.left)
        right = self.depth(node.right)
        return 1 + max(left, right)

    def flatten(self, node):
        out = []
        stack = [node]
        while stack:
            current = stack.pop()
            if current is None:
                continue
            out.append(current.value)
            stack.append(current.left)
            stack.append(current.right)
        return out


def walk_everything(root):
    seen = {}
    for child in root.children:
        if child.name in seen:
            continue
        seen[child.name] = walk_everything(child)
    return seen
'''
