#!/usr/bin/env python3
"""Build the homepage and its PDF from cv/main.tex with TeX Live.

Run python3 build.py from any directory. The build uses latexmk (XeLaTeX)
and make4ht. Both outputs are staged until both compilations succeed.
"""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parent
CV = ROOT / "cv"
PDF_NAME = "yang-huanyu.pdf"


def run(command, workdir, environment):
    result = subprocess.run(
        command, cwd=workdir, env=environment,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        errors="replace",
    )
    if result.returncode:
        raise SystemExit(result.stdout)


def main():
    with tempfile.TemporaryDirectory(prefix=".cv-build-", dir=ROOT) as temp:
        workdir = Path(temp) / "cv"
        shutil.copytree(CV, workdir, ignore=shutil.ignore_patterns(
            PDF_NAME, "main.aux", "main.out", "main.log", "main.fls",
            "main.xdv", "main.fdb_latexmk", "main.pdf",
        ))
        environment = os.environ.copy()
        latest_edit = max(p.stat().st_mtime for p in workdir.rglob("*") if p.is_file())
        environment.setdefault("SOURCE_DATE_EPOCH", str(int(latest_edit)))
        run(["latexmk", "-xelatex", "-halt-on-error", "-file-line-error",
             "-interaction=nonstopmode", "main.tex"], workdir, environment)

        # A separate job selects the web layout without changing the source.
        (workdir / "web.tex").write_text(
            "\\def\\WebEdition{1}\n\\input{main.tex}\n", encoding="utf-8"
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
