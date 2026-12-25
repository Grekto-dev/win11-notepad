"""Crash-safe file writing and change detection helpers."""
import contextlib
import errno
import os
import stat
import tempfile
import threading

_UMASK = os.umask(0)
os.umask(_UMASK)

# The folder refuses new files, but the file itself may still be writable
_NO_TEMP = {errno.EACCES, errno.EPERM, errno.EROFS, errno.ENOTSUP, errno.ENOSYS}


def file_signature(path):
    """Cheap fingerprint of a file on disk, or None when it does not exist."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size)


def write_file(path, data: bytes, private: bool = False, sync: str = "now"):
    """Write data so that an interruption leaves either the old or the new content.

    The content goes to a temporary file in the same folder, which then replaces the
    original. Symlinks are followed and the permissions of an existing file are kept.
    Hard links and files owned by somebody else are overwritten in place, because
    replacing them would break the link or change the owner.

    sync tells when to wait for the physical disk: "now", "later" (in a thread, since a
    busy hard disk takes a second or more and would freeze the window) or "never".
    """
    target = os.path.realpath(path)
    try:
        st = os.stat(target)
    except FileNotFoundError:
        st = None

    if st is not None:
        if not os.access(target, os.W_OK):
            raise PermissionError(errno.EACCES, os.strerror(errno.EACCES), str(path))
        if not stat.S_ISREG(st.st_mode) or st.st_nlink > 1 or st.st_uid != os.geteuid():
            _overwrite(target, data)
            _sync(target, sync)
            return
    try:
        fd, tmp = tempfile.mkstemp(prefix=".np-", suffix=".tmp", dir=os.path.dirname(target))
    except OSError as e:
        if st is None or e.errno not in _NO_TEMP:
            raise
        _overwrite(target, data)
        _sync(target, sync)
        return

    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            if sync == "now":
                os.fsync(f.fileno())
        if private:
            pass   # mkstemp already made it readable by the owner only
        elif st is not None:
            _copy_attributes(target, tmp, st)
        else:
            with contextlib.suppress(OSError):
                os.chmod(tmp, 0o666 & ~_UMASK)
        os.replace(tmp, target)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise
    _sync(target, sync)


def _copy_attributes(src, dst, st):
    if st.st_gid != os.stat(dst).st_gid:
        with contextlib.suppress(OSError):
            os.chown(dst, -1, st.st_gid)
    with contextlib.suppress(OSError):
        os.chmod(dst, stat.S_IMODE(st.st_mode))
    with contextlib.suppress(OSError):
        for name in os.listxattr(src):
            with contextlib.suppress(OSError):
                os.setxattr(dst, name, os.getxattr(src, name))


def _overwrite(target, data: bytes):
    # Truncate only after the new content is in, to shorten the window with a cut file
    fd = os.open(target, os.O_WRONLY)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
        f.flush()
        with contextlib.suppress(OSError):
            f.truncate(len(data))


def _sync(target, when: str):
    if when == "later":
        # Not a daemon: if the program closes now, it still waits for the disk
        threading.Thread(target=_sync_paths, args=(target,)).start()
    elif when == "now":
        _sync_paths(target)


def _sync_paths(target):
    for path in (target, os.path.dirname(target)):
        with contextlib.suppress(OSError):
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
