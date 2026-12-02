"""A simulated filesystem (in memory) and three tools over it."""

import copy
import posixpath

_SEED = {
    "/Downloads/invoice_2026-07.pdf": "%PDF-1.4 INVOICE #4471 Acme Corp July 2026 total $4,800",
    "/Downloads/invoice_2026-08.pdf": "%PDF-1.4 INVOICE #4512 Acme Corp Aug 2026 total $4,800",
    "/Downloads/IMG_2041.jpg": "\xff\xd8\xff BINARY",
    "/Downloads/IMG_2042.jpg": "\xff\xd8\xff BINARY",
    "/Downloads/notes.txt": "call dentist\nrenew passport\nask finance about the duplicate invoice",
    "/Downloads/report.pdf": "%PDF-1.4 Q3 planning report DRAFT",
    "/Downloads/setup.dmg": "BINARY installer",
    "/Downloads/untitled.txt": "INVOICE #4530 Globex Sept 2026 total $1,200  (pasted from email)",
    "/Archive/report.pdf": "%PDF-1.4 Q2 planning report FINAL",
    "/Finance/2026/invoice_2026-06.pdf": "%PDF-1.4 INVOICE #4390 June 2026",
}

FS = {}
LOG = []


def reset():
    global FS, LOG
    FS = copy.deepcopy(_SEED)
    LOG = []


def _norm(p):
    if not p.startswith("/"):
        raise ValueError(f"paths must be absolute, got {p!r}")
    return posixpath.normpath(p)


def list_files(directory="/", recursive=False):
    d = _norm(directory).rstrip("/") + "/"
    if d == "//":
        d = "/"
    if not any(p.startswith(d) for p in FS):
        raise FileNotFoundError(f"no such directory: {directory!r}")
    if recursive:
        return [{"path": p, "type": "file", "size_bytes": len(FS[p])} for p in sorted(FS) if p.startswith(d)]
    entries = {}
    for p, data in FS.items():
        if not p.startswith(d):
            continue
        rest = p[len(d) :]
        if "/" in rest:
            name = rest.split("/", 1)[0]
            entries[d + name] = {"path": d + name, "type": "dir"}
        else:
            entries[p] = {"path": p, "type": "file", "size_bytes": len(data)}
    return [entries[k] for k in sorted(entries)]


def read_file(path, max_chars=2000):
    p = _norm(path)
    if p in FS:
        content = FS[p]
        if "BINARY" in content:
            raise ValueError(f"cannot read {path!r}: binary file")
        return content[:max_chars]
    if any(q.startswith(p.rstrip("/") + "/") for q in FS):
        raise IsADirectoryError(f"{path!r} is a directory")
    raise FileNotFoundError(f"no such file: {path!r}")


def move_file(src, dst):
    s, d = _norm(src), _norm(dst)
    if s not in FS:
        raise FileNotFoundError(f"no such file: {src!r}")
    if d in FS:
        raise FileExistsError(f"destination already exists: {dst!r}")
    if any(q.startswith(d.rstrip("/") + "/") for q in FS):
        raise IsADirectoryError(f"destination {dst!r} is a directory; give a full file path")
    FS[d] = FS.pop(s)
    LOG.append(f"move {s} -> {d}")
    return {"moved": s, "to": d}


def dump_state():
    print("  Filesystem:")
    for p in sorted(FS):
        print(f"    {p}")
    print(f"  Mutations ({len(LOG)}):")
    for line in LOG:
        print(f"    {line}")


reset()
