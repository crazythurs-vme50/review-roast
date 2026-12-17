"""Build the online version: the same page and Python code, running in the visitor's browser.

Usage: python3 website/build.py --repository OWNER/NAME
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from review_roast.page_api import start_data  # noqa: E402

PYODIDE_VERSION = "314.0.8"
PYODIDE_URL = f"https://registry.npmjs.org/pyodide/-/pyodide-{PYODIDE_VERSION}.tgz"
PYODIDE_SHA512 = (
    "74Wq1kXOC+CCEzAfxuRAO701nAcCMLjf8NrwvWpu8S41dVMXwXmLQ05dYB+F4e46AdnGo0oq7YHSVUpHsoarLQ=="
)
PYODIDE_FILES = (
    "pyodide.mjs",
    "pyodide.asm.mjs",
    "pyodide.asm.wasm",
    "pyodide-lock.json",
    "python_stdlib.zip",
)
NOTICE = f"""This folder has unmodified files of Pyodide {PYODIDE_VERSION}, which is CPython built for browsers.

Pyodide: Mozilla Public License 2.0, source at https://github.com/pyodide/pyodide
Python: PSF License, https://docs.python.org/3/license.html
"""
DESCRIPTION = "Paste a peer review, get a silly card. Runs in your browser. Just for fun."


def fetch_pyodide(target: Path) -> None:
    """Download the pinned Pyodide release and unpack the files that the page needs.

    Raises:
        RuntimeError: If the download is not the expected release.
    """
    with urllib.request.urlopen(PYODIDE_URL, timeout=120) as response:
        data = response.read()
    if base64.b64encode(hashlib.sha512(data).digest()).decode() != PYODIDE_SHA512:
        raise RuntimeError("The Pyodide download does not match its checksum.")
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for name in PYODIDE_FILES:
            member = archive.extractfile(f"package/{name}")
            assert member is not None
            (target / name).write_bytes(member.read())


def pack_python(target: Path) -> None:
    """Zip the package. Fixed timestamps keep the file identical between builds."""
    package = ROOT / "review_roast"
    files = [*package.glob("*.py"), package / "llm_rules.md"]
    with zipfile.ZipFile(target, "w") as archive:
        for path in sorted(files):
            entry = zipfile.ZipInfo(path.relative_to(ROOT).as_posix())
            archive.writestr(entry, path.read_bytes(), zipfile.ZIP_DEFLATED)


def _sha256(text: str) -> str:
    return f"'sha256-{base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()}'"


def build_page(repository: str) -> str:
    """Turn the local page into the online one.

    A static host cannot send a fresh nonce, so the policy lists the hashes of the inline code.
    """
    owner, name = repository.split("/")
    address = f"https://{owner.lower()}.github.io/{name}/"
    page = (ROOT / "review_roast/static/index.html").read_text(encoding="utf-8")
    page = page.replace(' nonce="__NONCE__"', "")
    (style,) = re.findall(r"<style>(.*?)</style>", page, re.DOTALL)
    (script,) = re.findall(r"<script>(.*?)</script>", page, re.DOTALL)
    policy = (
        f"default-src 'none'; script-src {_sha256(script)} 'self' 'wasm-unsafe-eval'; style-src {_sha256(style)}; "
        "worker-src 'self'; connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'"
    )
    head = f"""<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="referrer" content="no-referrer">
<meta name="description" content="{DESCRIPTION}">
<meta property="og:type" content="website">
<meta property="og:title" content="Peer Review Clinic: which reviewer did you get?">
<meta property="og:description" content="{DESCRIPTION}">
<meta property="og:url" content="{address}">
<meta property="og:image" content="{address}preview.png">
<meta name="twitter:card" content="summary_large_image">"""
    for old, new in (
        ('<meta charset="utf-8">', head),
        ("<html ", f'<html data-source="https://github.com/{repository}" '),
    ):
        assert page.count(old) == 1, old
        page = page.replace(old, new)
    return page


def build(target: Path, repository: str, pyodide: Path | None = None) -> None:
    """Write the complete website to an empty folder.

    Args:
        target: Output folder. An existing one is replaced.
        repository: GitHub repository as OWNER/NAME, for the links on the page.
        pyodide: Folder with the Pyodide files. They are downloaded if it is missing.
    """
    if target.exists():
        shutil.rmtree(target)
    (target / "pyodide").mkdir(parents=True)
    (target / "index.html").write_text(build_page(repository), encoding="utf-8")
    (target / "start.json").write_text(json.dumps(start_data()))
    shutil.copy(ROOT / "website/engine.js", target)
    shutil.copy(ROOT / "docs/cards-en.png", target / "preview.png")
    pack_python(target / "review_roast.zip")
    (target / "pyodide/NOTICE.txt").write_text(NOTICE)
    if pyodide is None:
        fetch_pyodide(target / "pyodide")
    else:
        for name in PYODIDE_FILES:
            shutil.copy(pyodide / name, target / "pyodide")


def main() -> None:
    """Run the build from the command line or from GitHub Actions."""
    parser = argparse.ArgumentParser(description="Build the online version of review-roast.")
    parser.add_argument(
        "--repository",
        default=os.environ.get("GITHUB_REPOSITORY"),
        help="GitHub repository as OWNER/NAME (default: GITHUB_REPOSITORY).",
    )
    parser.add_argument("--output", type=Path, default=ROOT / "_site", help="Output folder.")
    parser.add_argument("--pyodide", type=Path, help="Use the Pyodide files in this folder.")
    args = parser.parse_args()
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repository or ""):
        parser.error("--repository must look like OWNER/NAME.")
    build(args.output, args.repository, args.pyodide)
    print(f"Built {args.output}")


if __name__ == "__main__":
    main()
