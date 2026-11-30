"""The project lock decides 'this computer' by a machine id, not the host name (a Mac's host name follows its
network: 'MacBook-Pro---Laura-L.local' one day, 'MacBookPro.lan' the next, seen in a student's log)."""
from __future__ import annotations

import time

from aurora.core.io import lock as lockmod


def test_lock_of_this_machine_under_another_host_name_is_stale(monkeypatch):
    """A Mac's host name follows its network: the lock of a crashed AURORA of this computer is still recognised."""
    monkeypatch.setattr(lockmod, "_machine", lambda: "m1")
    dead = 2 ** 22 + 12345
    while lockmod.pid_alive(dead):
        dead += 1
    info = lockmod.LockInfo(pid=dead, host="Lauras-MacBook-Air.local", machine="m1", time=time.time())
    monkeypatch.setattr(lockmod, "_host", lambda: "dhcp-10-20-30-40.example.edu")
    assert info.here() and info.stale()
    other = lockmod.LockInfo(pid=dead, host="Lauras-MacBook-Air.local", machine="m2", time=time.time())
    assert not other.here() and not other.stale()       # another computer: only its age frees it
    old = lockmod.LockInfo(pid=dead, host="Lauras-MacBook-Air.local", time=time.time())
    assert not old.here()                                # a lock of AURORA 0.4.2 (no machine): host names, as before


def test_lock_file_carries_the_machine_digest(tmp_path):
    lk, other = lockmod.ProjectLock.acquire(tmp_path)
    try:
        assert other is None
        info = lockmod.LockInfo.read(tmp_path / ".aurora" / lockmod.LOCK_NAME)
        assert info.machine == lockmod._machine()
        assert len(info.machine) in (0, 24)
    finally:
        lk.release()
