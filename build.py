#!/usr/bin/env python3
"""Build the homepage and its PDF from cv/main.tex with TeX Live.

Run python3 build.py from any directory. The build uses latexmk (XeLaTeX)
and make4ht. Both outputs are staged until both compilations succeed.
"""

from datetime import datetime
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parent
CV = ROOT / "cv"
PDF_NAME = "yang-huanyu.pdf"


def website_update_date():
    zone = ZoneInfo("Asia/Singapore")
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch is None and (ROOT / ".git").exists() and shutil.which("git"):
        # A fresh checkout should keep the date of the last website change.
        inputs = ["cv", ":(exclude)cv/yang-huanyu.pdf", "fonts", "styles.css", "favicon.ico", "build.py"]
        status = subprocess.run(["git", "status", "--porcelain", "--", *inputs],
                                cwd=ROOT, capture_output=True, text=True)
        if status.returncode == 0 and not status.stdout:
            commit = subprocess.run(["git", "log", "-1", "--format=%ct", "--", *inputs],
                                    cwd=ROOT, capture_output=True, text=True)
            if commit.returncode == 0:
                epoch = commit.stdout.strip() or None
    if epoch is None:
        return datetime.now(zone).date()
    return datetime.fromtimestamp(int(epoch), zone).date()


def run(command, workdir, environment):
    result = subprocess.run(
        command, cwd=workdir, env=environment,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        errors="replace",
    )
    if result.returncode:
        raise SystemExit(result.stdout)


def main():
    updated = website_update_date()
    with tempfile.TemporaryDirectory(prefix=".cv-build-", dir=ROOT) as temp:
        workdir = Path(temp) / "cv"
        shutil.copytree(CV, workdir, ignore=shutil.ignore_patterns(
            PDF_NAME, "main.aux", "main.out", "main.log", "main.fls",
            "main.xdv", "main.fdb_latexmk", "main.pdf",
        ))
        environment = os.environ.copy()
        latest_edit = max(p.stat().st_mtime for p in workdir.rglob("*")
                          if p.is_file() and p.name not in {"website.cfg", "web-layout.tex"})
        environment.setdefault("SOURCE_DATE_EPOCH", str(int(latest_edit)))
        run(["latexmk", "-xelatex", "-halt-on-error", "-file-line-error",
             "-interaction=nonstopmode", "main.tex"], workdir, environment)

        # Make each stylesheet revision a distinct URL for returning visitors.
        style_version = sha256((ROOT / "styles.css").read_bytes()).hexdigest()[:12]
        (workdir / "web.tex").write_text(
            "\\def\\WebEdition{1}\n"
            f"\\def\\WebStyleVersion{{{style_version}}}\n"
            f"\\def\\WebUpdatedISO{{{updated.isoformat()}}}\n"
            f"\\def\\WebUpdatedDate{{{updated.day} {updated:%B %Y}}}\n"
            "\\input{main.tex}\n", encoding="utf-8"
        )
        run(["make4ht", "-u", "-f", "html5-common_domfilters",
             "-c", "website.cfg", "web.tex"], workdir, environment)

        page = workdir / "web.html"
        # The generated page records the editable source in its metadata.
        html = page.read_text(encoding="utf-8").replace(
            'name="src" content="web.tex"', 'name="src" content="cv/main.tex"'
        )
        metrics = (workdir / "web-metrics.css").read_text(encoding="utf-8")
        html = html.replace("</head>", "<style>\n:root {\n" + metrics + "}\n</style>\n</head>", 1)
        page.write_text("\n".join(line.rstrip() for line in html.rstrip().splitlines()) + "\n",
                        encoding="utf-8")
        (workdir / "main.pdf").replace(CV / PDF_NAME)
        page.replace(ROOT / "index.html")
    print("Built index.html and cv/yang-huanyu.pdf")


if __name__ == "__main__":
    main()
