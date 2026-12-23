"""A backup must give back what the pipeline reads, and must notice damage."""
import gzip
import io
import json
import tarfile
import zipfile

import pytest

from pipeline import backup, names, nse_pr


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    notices = root / "data/raw/bse_notices/2025"
    actions = root / "data/raw/nse_pr/2025"
    for d in (notices, actions, root / "data/work/cache", root / "site/data"):
        d.mkdir(parents=True)
    with gzip.open(notices / "20250102.jsonl.gz", "wt", encoding="utf-8") as fh:
        fh.write(json.dumps({"notice": "20250102-1", "content": "Issue price ₹98", "html": "<html>"}, ensure_ascii=False) + "\n")
    with gzip.open(notices / "20250101.jsonl.gz", "wt"):
        pass  # a holiday: no notices, but the day must count as downloaded
    with zipfile.ZipFile(actions / "PR20250102.zip", "w") as zf:
        zf.writestr("Bc020125.csv", "a,b\r\n1,2\r\n")
        zf.writestr("Pd020125.csv", "prices")
        zf.writestr("An020125.txt", "announcements")
    (root / "data/work/nse_ipos_2025.csv").write_text("symbol\nX\n")
    (root / "data/work/cache/big.pkl").write_bytes(b"x")
    (root / "data/work/cache/company_names_2025_1.csv").write_text("symbol,name\n")
    (root / "site/data/ipos.json").write_text("[]")
    return root


def test_a_backup_restores_what_the_pipeline_reads(project, tmp_path):
    file, new = tmp_path / "records.tar", tmp_path / "new"
    backup.make("records", file, project)
    assert backup.check(file) == 6
    backup.restore(file, new)
    with gzip.open(new / "data/raw/bse_notices/2025/20250102.jsonl.gz", "rt", encoding="utf-8") as fh:
        assert [json.loads(line) for line in fh] == [{"notice": "20250102-1", "content": "Issue price ₹98"}]
    assert gzip.open(new / "data/raw/bse_notices/2025/20250101.jsonl.gz").read() == b""
    with zipfile.ZipFile(new / "data/raw/nse_pr/2025/PR20250102.zip") as zf:
        assert zf.namelist() == ["Bc020125.csv"] and zf.read("Bc020125.csv") == b"a,b\r\n1,2\r\n"
    assert (new / "data/work/nse_ipos_2025.csv").exists()
    assert [p.name for p in (new / "data/work/cache").iterdir()] == ["company_names_2025_1.csv"]


def test_backups_that_share_an_archive_both_come_back(project, tmp_path, monkeypatch):
    new = tmp_path / "new"
    for kind in ("records", "nse-index"):
        backup.make(kind, tmp_path / f"{kind}.tar", project)
        backup.restore(tmp_path / f"{kind}.tar", new)
    with zipfile.ZipFile(new / "data/raw/nse_pr/2025/PR20250102.zip") as zf:
        assert {m: zf.read(m) for m in zf.namelist()} == {"Bc020125.csv": b"a,b\r\n1,2\r\n", "Pd020125.csv": b"prices"}
    # Names can't be read from an archive that lost its announcements.
    with pytest.raises(SystemExit, match="no announcements"):
        monkeypatch.setattr(nse_pr, "RAW_DIR", new / "data/raw/nse_pr")
        monkeypatch.setattr(names, "CACHE", tmp_path / "empty")
        names._year(2025)


def test_restoring_never_replaces_a_file(project, tmp_path):
    file = tmp_path / "records.tar"
    backup.make("records", file, project)
    ours = project / "data/work/nse_ipos_2025.csv"
    ours.write_text("newer")
    backup.restore(file, project)
    assert ours.read_text() == "newer"


def test_a_damaged_backup_is_refused(project, tmp_path):
    file, bad = tmp_path / "records.tar", tmp_path / "bad.tar"
    backup.make("records", file, project)
    with tarfile.open(file) as old, tarfile.open(bad, "w") as new:
        for info in old:
            data = old.extractfile(info).read()
            if info.name == "sha256.json":
                data = data.replace(b"a", b"b")
                info.size = len(data)
            new.addfile(info, io.BytesIO(data))
    with pytest.raises(SystemExit, match="damaged"):
        backup.restore(bad, tmp_path / "new")
