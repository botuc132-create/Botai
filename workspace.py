import os
import shutil
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

MAX_EXTRACTED_BYTES = 500 * 1024 * 1024
MAX_FILES = 12000


def _safe_destination(root: Path, name: str) -> Path:
    # Normalize archive paths and reject traversal/absolute paths.
    p = PurePosixPath(name.replace("\\", "/"))
    if p.is_absolute() or ".." in p.parts:
        raise ValueError("Archive contains an unsafe path")
    dest = (root / Path(*p.parts)).resolve()
    if root.resolve() not in dest.parents and dest != root.resolve():
        raise ValueError("Archive path escapes workspace")
    return dest


def _extract_zip(src: Path, root: Path):
    total = 0
    with zipfile.ZipFile(src) as zf:
        infos = zf.infolist()
        if len(infos) > MAX_FILES:
            raise ValueError("Archive contains too many files")
        for info in infos:
            dest = _safe_destination(root, info.filename)
            if info.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
                continue
            total += info.file_size
            if total > MAX_EXTRACTED_BYTES:
                raise ValueError("Archive expands beyond 500 MB limit")
            # Reject symlinks in ZIP metadata.
            mode = (info.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                raise ValueError("Symlinks are not accepted in uploaded archives")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as r, open(dest, "wb") as w:
                shutil.copyfileobj(r, w)


def _extract_tar(src: Path, root: Path):
    total = 0
    with tarfile.open(src, "r:*") as tf:
        members = tf.getmembers()
        if len(members) > MAX_FILES:
            raise ValueError("Archive contains too many files")
        for m in members:
            dest = _safe_destination(root, m.name)
            if m.issym() or m.islnk() or not (m.isfile() or m.isdir()):
                continue
            if m.isdir():
                dest.mkdir(parents=True, exist_ok=True)
                continue
            total += m.size
            if total > MAX_EXTRACTED_BYTES:
                raise ValueError("Archive expands beyond 500 MB limit")
            dest.parent.mkdir(parents=True, exist_ok=True)
            stream = tf.extractfile(m)
            if stream:
                with stream, open(dest, "wb") as w:
                    shutil.copyfileobj(stream, w)


def prepare_workspace(source: Path | None, base: str, job_id: str) -> Path:
    root = Path(base) / job_id
    root.mkdir(parents=True, exist_ok=False)
    if source is None:
        return root
    suffix = source.suffix.lower()
    if suffix == ".zip":
        _extract_zip(source, root)
    elif suffix in {".tar", ".gz", ".tgz"}:
        _extract_tar(source, root)
    else:
        shutil.copy2(source, root / source.name)
    return root


def make_result_archive(workspace: Path, output_dir: str, job_id: str) -> Path:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"result-{job_id}.zip"
    if target.exists():
        target.unlink()
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in workspace.rglob("*"):
            if path.is_file() and not any(part in {".git", "__pycache__", ".venv", "node_modules"} for part in path.parts):
                zf.write(path, path.relative_to(workspace))
    return target


def find_apks(workspace: Path) -> list[Path]:
    return sorted(workspace.rglob("*.apk"), key=lambda p: p.stat().st_mtime, reverse=True)


def cleanup_workspace(workspace: Path):
    shutil.rmtree(workspace, ignore_errors=True)
