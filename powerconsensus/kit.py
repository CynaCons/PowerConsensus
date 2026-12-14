"""Run folders, work folders, git, status.md: the plumbing around the steps."""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


def write_text(path, text: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


def read_text(path) -> str:
    return Path(path).read_text(encoding="utf-8")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_text(s: str) -> str:
    return sha256_bytes(s.encode("utf-8"))


def sha256_file(path) -> str:
    return sha256_bytes(Path(path).read_bytes())


def hash_tree(root: Path, rel_base: Path = None) -> dict:
    rel_base = rel_base or root
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[p.relative_to(rel_base).as_posix()] = sha256_file(p)
    return out


@dataclass
class Paths:
    runs: Path
    run: str

    @property
    def repo(self) -> Path:
        return self.runs / self.run

    @property
    def facilitator(self) -> Path:
        return self.runs / f"{self.run}-facilitator"

    @property
    def work(self) -> Path:
        return self.runs / "work" / self.run

    @property
    def record(self) -> Path:
        return self.facilitator / "record"


def unique_run_name(runs: Path, base: str) -> str:
    name, n = base, 1
    while (runs / name).exists() or (runs / f"{name}-facilitator").exists():
        n += 1
        name = f"{base}-{n}"
    return name


def git(repo: Path, *args: str, check=True) -> str:
    env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1")
    p = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8", env=env)
    if check and p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {p.stderr.strip()}")
    return p.stdout


def git_init(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "core.autocrlf", "false")
    git(repo, "config", "core.safecrlf", "false")
    git(repo, "config", "user.name", "powerconsensus")
    git(repo, "config", "user.email", "powerconsensus@localhost")
    git(repo, "config", "commit.gpgsign", "false")


def git_step(repo: Path, step: str, tag: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", f"step {step}")
    git(repo, "tag", "-f", tag)


def mirror(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    if src.exists():
        shutil.copytree(src, dst)
    else:
        dst.mkdir(parents=True)


def sync_in(paths: Paths, work_dir: Path, author: bool, actor: str) -> None:
    """Before a turn: inputs/, shared/ and status.md go into the actor's work folder."""
    work_dir.mkdir(parents=True, exist_ok=True)
    mirror(paths.repo / "inputs", work_dir / "inputs")
    mirror(paths.repo / "shared", work_dir / "shared")
    status = paths.repo / "status.md"
    if status.exists():
        shutil.copyfile(status, work_dir / "status.md")
    priv = work_dir / "private"
    priv.mkdir(exist_ok=True)
    if author:
        src = paths.repo / "private" / actor
        if src.exists():
            shutil.copytree(src, priv, dirs_exist_ok=True)


def copy_back(paths: Paths, work_dir: Path, actor: str) -> list:
    """After a turn: the author's private/ goes back into the run repository."""
    src = work_dir / "private"
    dst = paths.repo / "private" / actor
    dst.mkdir(parents=True, exist_ok=True)
    written = []
    if src.exists():
        for p in sorted(src.rglob("*")):
            if p.is_file():
                rel = p.relative_to(src)
                (dst / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, dst / rel)
                written.append(f"private/{actor}/{rel.as_posix()}")
    return written
