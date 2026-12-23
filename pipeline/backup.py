"""Copy the downloaded data to small files that can be kept elsewhere, and put them back.

Four backups:
  records     BSE's notices, NSE's corporate actions, company names, the IPO lists and returns, the
              site's data. The notices take days to download; the rest is small.
  nse-prices  NSE's daily price files.
  bse-prices  BSE's daily price files.
  nse-index   NSE's index and SME price files. These three take an hour or two to download again.

Left out: the web page saved around each notice (its text and links are kept), BSE's notices as
PDFs and anchor letters (their text is kept), NSE's announcement files, and caches.

Each backup is a .tar of .tar.xz parts, one per source and year. A file from a downloaded .zip is
stored as "<path>.zip/<file>", which compresses far better than the .zip itself; restoring makes
the .zip again. The files inside are byte for byte the same.

Usage:
  python -m pipeline.backup make records /somewhere/records.tar
  python -m pipeline.backup check /somewhere/records.tar      # reads it all back and compares
  python -m pipeline.backup restore /somewhere/records.tar    # never replaces a file that exists

records and nse-index each hold part of NSE's PR archives, so restoring adds what an existing .zip lacks.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import lzma
import re
import tarfile
import zipfile
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKERS = 3  # leaves a core for a download running at the same time

# source -> (folder, files, which files of a .zip to keep)
SOURCES = {
    "records": {"bse_notices": ("data/raw/bse_notices", "*", None),
                "nse_corporate_actions": ("data/raw/nse_pr", "*", r"bc\d"),
                "nse_lists": ("data/raw/nse_lists", "*", None), "results": ("data/work", "*", None),
                "company_names": ("data/work/cache", "company_names_*.csv", None),
                "site_data": ("site/data", "*", None)},
    "nse-prices": {"nse_prices": ("data/raw/nse_bhavcopy", "*", None)},
    "bse-prices": {"bse_prices": ("data/raw/bse_bhavcopy", "*", None)},
    "nse-index": {"nse_index": ("data/raw/nse_pr", "*", r"pd\d")},
}
SKIPPED_DIRS = {"cache", "__pycache__"}


def without_page(line: str) -> str:
    """A saved notice without the web page it came from, which nothing reads."""
    notice = json.loads(line)
    notice.pop("html", None)
    return json.dumps(notice, ensure_ascii=False) + "\n"


def contents(path: Path, root: Path, keep: str | None) -> list[tuple[str, bytes]]:
    """What the backup holds for one file, as (name, bytes)."""
    name = path.relative_to(root).as_posix()
    if name.endswith(".jsonl.gz"):
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            return [(name, "".join(map(without_page, fh)).encode())]
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as zf:
            members = [m for m in zf.namelist() if not m.endswith("/")]
            if keep:
                members = [m for m in members if re.match(keep, m.rsplit("/", 1)[-1], re.I)]
            return [(f"{name}/{m}", zf.read(m)) for m in members]
    return [(name, path.read_bytes())]


def plan(kind: str, root: Path) -> dict[str, tuple[list[Path], str | None]]:
    """The backup's parts: one per source and year folder."""
    parts: dict[str, tuple[list[Path], str | None]] = {}
    for source, (folder, files, keep) in SOURCES[kind].items():
        base = root / folder
        for path in sorted(p for p in base.rglob(files) if p.is_file() and p.suffix != ".tmp"):
            below = path.relative_to(base).parts
            if SKIPPED_DIRS & set(below):
                continue
            part = f"{source}-{below[0]}" if len(below) > 1 else source
            parts.setdefault(part, ([], keep))[0].append(path)
    return parts


def build_part(item: tuple[str, tuple[list[Path], str | None]], root: Path) -> tuple[str, bytes, dict[str, str]]:
    part, (paths, keep) = item
    out, sums = io.BytesIO(), {}
    with lzma.open(out, "wb", preset=6) as xz, tarfile.open(fileobj=xz, mode="w") as tar:
        for path in paths:
            for name, data in contents(path, root, keep):
                info = tarfile.TarInfo(name)
                info.size, info.mtime = len(data), int(path.stat().st_mtime)
                tar.addfile(info, io.BytesIO(data))
                sums[name] = hashlib.sha256(data).hexdigest()
    return part, out.getvalue(), sums


def make(kind: str, target: Path, root: Path = ROOT) -> None:
    if target.exists():
        raise SystemExit(f"{target} already exists")
    tmp, sums = target.with_name(target.name + ".tmp"), {}
    with tarfile.open(tmp, "w") as tar, ProcessPoolExecutor(WORKERS) as pool:
        def add(name: str, data: bytes) -> None:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))

        for part, data, part_sums in pool.map(partial(build_part, root=root), plan(kind, root).items()):
            add(f"{part}.tar.xz", data)
            sums[part] = part_sums
            print(f"{part}: {len(part_sums)} files, {len(data) / 1e6:.1f} MB", flush=True)
        add("sha256.json", json.dumps(sums, indent=0).encode())
    tmp.rename(target)
    print(f"{target}: {sum(map(len, sums.values()))} files, {target.stat().st_size / 1e6:.0f} MB")


def _read(backup: Path):
    """Each part's files, checked against the sums made from the originals."""
    with tarfile.open(backup) as outer:
        sums = json.loads(outer.extractfile("sha256.json").read())
        for part, expected in sums.items():
            files = {}
            with lzma.open(outer.extractfile(f"{part}.tar.xz")) as xz, tarfile.open(fileobj=xz, mode="r|") as tar:
                for info in tar:
                    files[info.name] = tar.extractfile(info).read()
            if {n: hashlib.sha256(d).hexdigest() for n, d in files.items()} != expected:
                raise SystemExit(f"{backup}: {part} is damaged")
            yield part, files


def check(backup: Path) -> int:
    count = 0
    for _, files in _read(backup):
        count += len(files)
    print(f"{backup}: all {count} files read back correctly")
    return count


def write_zip(target: Path, members: dict[str, bytes]) -> bool:
    """Save the members the .zip at this path does not have yet. False if it has them all."""
    old = {}
    if target.exists():
        with zipfile.ZipFile(target) as zf:
            old = {m: zf.read(m) for m in zf.namelist()}
        if members.keys() <= old.keys():
            return False
    tmp = target.with_name(target.name + ".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
        for member, content in {**members, **old}.items():
            zf.writestr(member, content)
    tmp.rename(target)
    return True


def write_file(target: Path, data: bytes) -> bool:
    if target.exists():
        return False
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_bytes(data)
    tmp.rename(target)
    return True


def restore(backup: Path, root: Path = ROOT) -> None:
    written = kept = 0
    for _, files in _read(backup):
        whole: dict[str, bytes | dict[str, bytes]] = {}
        for name, data in files.items():
            archive, inside, member = name.partition(".zip/")
            if inside:
                whole.setdefault(f"{archive}.zip", {})[member] = data
            else:
                whole[name] = gzip.compress(data, mtime=0) if name.endswith(".jsonl.gz") else data
        for name, data in whole.items():
            target = root / name
            if not target.resolve().is_relative_to(root.resolve()):
                raise SystemExit(f"{backup}: {name} is outside the project")
            target.parent.mkdir(parents=True, exist_ok=True)
            saved = write_zip(target, data) if isinstance(data, dict) else write_file(target, data)
            written, kept = written + saved, kept + (not saved)
    print(f"{written} files restored, {kept} already there and left alone")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("kind", choices=SOURCES)
    m.add_argument("file", type=Path)
    for cmd in ("check", "restore"):
        sub.add_parser(cmd).add_argument("file", type=Path)
    args = p.parse_args()
    if args.cmd == "make":
        make(args.kind, args.file)
    else:
        {"check": check, "restore": restore}[args.cmd](args.file)


if __name__ == "__main__":
    main()
