"""Keep data/ across Cloud Run redeploys: restore it from a mirror folder at start, then copy changes back.

The store and onboarding still read and write the container's own disk, as before, so a voice turn never waits on
Cloud Storage. This module copies that disk to and from a mirror folder. On Cloud Run the mirror is a Cloud Storage
bucket mounted as a volume (gs://hunar-state-<project number> at /mnt/state). Locally and in the tests it is off.

  - At start, before the store loads: every file in the mirror is copied into data/.
  - Every HUNAR_STATE_SYNC seconds (5): files whose size or modified time changed are copied to the mirror, and files
    gone from data/ (Ops → Reset, a removed onboarding draft) are removed from it.
  - At shutdown (Cloud Run sends SIGTERM before it stops a revision): one last pass.

Half-written files (*.tmp, onboarding's seed.tmp/) are skipped. A file that changes while it is being copied is copied
again on the next pass. With one instance (max-instances 1) there is one writer. During a redeploy the new revision
starts from the last pass, so changes the old revision makes in those few seconds can be lost.
"""

from __future__ import annotations

import logging
import os
import shutil
import threading
from pathlib import Path

log = logging.getLogger("hunar.persist")


def _skip(rel: Path) -> bool:
    return any(part.endswith(".tmp") or part.startswith(".") for part in rel.parts)


def _files(root: Path) -> dict[str, os.stat_result]:
    """Every file under root that is worth keeping, by its path relative to root."""
    out: dict[str, os.stat_result] = {}
    if not root.is_dir():
        return out
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath)
        dirnames[:] = [n for n in dirnames if not _skip(Path(n))]
        for name in filenames:
            rel = (here / name).relative_to(root)
            if _skip(rel):
                continue
            try:
                out[rel.as_posix()] = (here / name).stat()
            except FileNotFoundError:
                pass  # removed while we walked
    return out


class Mirror:
    def __init__(self, data: Path, mirror: Path, every: float = 5.0):
        self.data, self.mirror, self.every = Path(data), Path(mirror), every
        self._seen: dict[str, tuple[int, int]] = {}  # path -> (size, mtime) of the local file when it was last copied
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def restore(self) -> int:
        """Copy every file in the mirror into data/. Returns how many were copied."""
        n = 0
        with self._lock:
            for rel in _files(self.mirror):
                dst = self.data / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(self.mirror / rel, dst)
                st = dst.stat()
                self._seen[rel] = (st.st_size, st.st_mtime_ns)
                n += 1
        log.info("state: restored %d files from %s", n, self.mirror)
        return n

    def sync(self) -> tuple[int, int]:
        """Copy changed files to the mirror and remove the ones gone from data/. Returns (copied, removed)."""
        copied = removed = 0
        failed: list[str] = []
        with self._lock:
            now = _files(self.data)
            for rel, st in now.items():
                key = (st.st_size, st.st_mtime_ns)
                if self._seen.get(rel) == key:
                    continue
                try:
                    dst = self.mirror / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(self.data / rel, dst)
                except FileNotFoundError:
                    continue  # removed locally while we copied: the next pass removes it from the mirror
                except OSError as e:
                    failed.append(f"{rel}: {e}")
                    continue  # left unseen, so the next pass tries again
                # the size and time from before the copy: a write during the copy shows up as a change next pass
                self._seen[rel] = key
                copied += 1
            for rel in [r for r in self._seen if r not in now]:
                try:
                    (self.mirror / rel).unlink(missing_ok=True)
                except OSError as e:
                    failed.append(f"{rel}: {e}")
                    continue
                del self._seen[rel]
                self._prune((self.mirror / rel).parent)
                removed += 1
        if failed:
            log.warning("state: %d files not mirrored, retrying next pass: %s", len(failed), "; ".join(failed[:3]))
        return copied, removed

    def _prune(self, folder: Path) -> None:
        """Remove folders the last removal left empty, up to the mirror itself."""
        while folder != self.mirror and self.mirror in folder.parents:
            try:
                folder.rmdir()
            except OSError:
                return  # not empty, or already gone
            folder = folder.parent

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True, name="state-mirror")
            self._thread.start()

    def _run(self) -> None:
        while not self._stop.wait(self.every):
            self._pass()

    def _pass(self) -> None:
        try:
            copied, removed = self.sync()
            if copied or removed:
                log.debug("state: %d copied, %d removed", copied, removed)
        except Exception as e:  # never let a Cloud Storage hiccup stop the thread
            log.warning("state: mirror pass failed: %s", e)

    def stop(self) -> None:
        """Stop the thread and make one last pass (at shutdown)."""
        self._stop.set()
        self._pass()


def from_settings(s) -> Mirror | None:
    """The mirror from HUNAR_STATE_MIRROR, or None when it is unset or the folder is not there."""
    if not s.state_mirror:
        return None
    if not Path(s.state_mirror).is_dir():
        # without this check a missing mount would be "mirrored" onto the container's own disk and lost all the same
        log.error("state: HUNAR_STATE_MIRROR=%s is not a folder; state will not survive a restart", s.state_mirror)
        return None
    return Mirror(s.data_dir, Path(s.state_mirror), s.state_sync)
