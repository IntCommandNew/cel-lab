"""Read the D3 experiment's PyTorch checkpoints (`.pt`) without PyTorch.

A `.pt` file is a zip archive: `<name>/data.pkl` is a pickle of the saved object and
`<name>/data/<key>` holds the raw bytes of each tensor. The pickle refers to PyTorch functions to
rebuild the tensors; this reader maps exactly those to NumPy and refuses every other global, so a
checkpoint can only produce plain data (dicts, lists, numbers, strings, arrays) and never runs
code. The app must not import torch (AGENTS.md), and loading a pickle with the standard
unpickler would run whatever the file asks for.
"""

from __future__ import annotations

import collections
import io
import pickle
import zipfile
from pathlib import Path

import numpy as np

_DTYPES = {
    "FloatStorage": np.float32,
    "DoubleStorage": np.float64,
    "HalfStorage": np.float16,
    "LongStorage": np.int64,
    "IntStorage": np.int32,
    "ShortStorage": np.int16,
    "CharStorage": np.int8,
    "ByteStorage": np.uint8,
    "BoolStorage": np.bool_,
}


class CheckpointError(ValueError):
    """The file is not a checkpoint this reader understands (or asks for anything but data)."""


class _StorageType:
    def __init__(self, name: str) -> None:
        self.dtype = _DTYPES[name]


def _rebuild_tensor(storage, offset, size, stride, *_ignored) -> np.ndarray:
    if not size:
        return storage[offset].copy()
    end = offset + sum((s - 1) * st for s, st in zip(size, stride, strict=True)) + 1
    if offset < 0 or end > storage.size:
        raise CheckpointError("tensor outside its storage")
    view = np.lib.stride_tricks.as_strided(
        storage[offset:],
        shape=tuple(size),
        strides=tuple(s * storage.itemsize for s in stride),
        writeable=False,
    )
    return np.array(view)


def load_checkpoint(path: str | Path) -> dict:
    """The object saved with torch.save, tensors as NumPy arrays."""
    try:
        archive = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as exc:
        raise CheckpointError(f"{path}: not a PyTorch zip checkpoint ({exc})") from exc
    with archive:
        names = archive.namelist()
        pickles = [n for n in names if n.endswith("/data.pkl")]
        if len(pickles) != 1:
            raise CheckpointError(f"{path}: no single data.pkl in the archive")
        prefix = pickles[0][: -len("data.pkl")]
        if f"{prefix}byteorder" in names and archive.read(f"{prefix}byteorder") != b"little":
            raise CheckpointError(f"{path}: big-endian checkpoints are not supported")

        class Unpickler(pickle.Unpickler):
            def find_class(self, module: str, name: str):
                if (module, name) == ("torch._utils", "_rebuild_tensor_v2"):
                    return _rebuild_tensor
                if module == "torch" and name in _DTYPES:
                    return _StorageType(name)
                if (module, name) == ("collections", "OrderedDict"):
                    return collections.OrderedDict
                raise CheckpointError(f"{path}: refused to load {module}.{name}")

            def persistent_load(self, pid):
                if not (isinstance(pid, tuple) and pid and pid[0] == "storage"):
                    raise CheckpointError(f"{path}: unknown reference {pid!r:.60}")
                storage_type, key = pid[1], pid[2]
                if not isinstance(storage_type, _StorageType):
                    raise CheckpointError(f"{path}: unknown storage type")
                raw = archive.read(f"{prefix}data/{key}")
                return np.frombuffer(raw, dtype=storage_type.dtype)

        try:
            return Unpickler(io.BytesIO(archive.read(pickles[0]))).load()
        except (pickle.UnpicklingError, KeyError, EOFError, TypeError) as exc:
            raise CheckpointError(f"{path}: {exc}") from exc
