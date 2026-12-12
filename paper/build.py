"""Create a deterministic arXiv source archive, compile its unpacked bytes and check the log."""
import argparse
import gzip
import hashlib
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

PAPER = Path(__file__).resolve().parent
ROOT = PAPER.parent
OUTPUT = ROOT / "output"
FILES = ("main.tex", "evidence.tex")
EPOCH = 1797033600


def bundle():
    OUTPUT.mkdir(exist_ok=True)
    path = OUTPUT / "Coded-Fleet-source.tar.gz"
    with gzip.GzipFile(path, "wb", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w", format=tarfile.USTAR_FORMAT) as tar:
            for name in FILES:
                body = (PAPER / name).read_bytes()
                member = tarfile.TarInfo(name)
                member.size = len(body)
                tar.addfile(member, io.BytesIO(body))
    return path


def unpack(archive, dest):
    """Accept only the exact known, regular, top-level source files."""
    with tarfile.open(archive, "r:gz") as tar:
        if tuple(tar.getnames()) != FILES:
            raise ValueError("unexpected source file list")
        for name in FILES:
            if not tar.getmember(name).isfile():
                raise ValueError("nonregular source file")
            content = tar.extractfile(name).read()
            if content != (PAPER / name).read_bytes():
                raise ValueError(f"archive copy differs from {name}")
            (dest / name).write_bytes(content)


def compile_bundle(archive):
    work = ROOT / "work"
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work, prefix="tex-", ignore_cleanup_errors=True) as tmp:
        path = Path(tmp)
        unpack(archive, path)
        env = dict(os.environ, SOURCE_DATE_EPOCH=str(EPOCH), FORCE_SOURCE_DATE="1", TZ="UTC")
        # Keep generated TeX caches and the build log out of the submission.
        env.update(TEXMFVAR=str(work / "texvar"), TEXMFCONFIG=str(work / "texconfig"))
        for turn in range(3):
            result = subprocess.run(
                ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "-no-shell-escape", "main.tex"],
                cwd=path, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            (work / "paper-build.log").write_text(result.stdout)
            if result.returncode:
                raise SystemExit(result.stdout[-2400:])
        log = (path / "main.log").read_text(errors="replace")
        (work / "paper-tex.log").write_text(log)
        warnings = [line for line in log.splitlines() if re.search(
            r"Overfull|LaTeX Warning|Package .* Warning|undefined references|Missing character|Rerun to get", line)]
        dest = OUTPUT / "pdf" / "Coded-Fleet.pdf"
        dest.parent.mkdir(exist_ok=True)
        if warnings:
            shutil.copyfile(path / "main.pdf", work / "review.pdf")
            raise SystemExit("\n".join(warnings))
        shutil.copyfile(path / "main.pdf", dest)
        return dest


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="compile the existing archive without repacking")
    args = cli.parse_args()
    archive = OUTPUT / "Coded-Fleet-source.tar.gz" if args.check else bundle()
    pdf = compile_bundle(archive)
    for path in (archive, pdf):
        print(hashlib.sha256(path.read_bytes()).hexdigest(), path.relative_to(ROOT))


if __name__ == "__main__":
    main()
