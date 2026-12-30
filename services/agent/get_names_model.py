"""Download the model that finds names (names.py) into names_model/, unless it is already there. Standard library only."""
import hashlib
import io
import tarfile
import urllib.request
from pathlib import Path

URL = "https://github.com/ydray1077/ogen/releases/download/names-model-1/names_model.tar.gz"
SHA256 = "d9ff5b8382856e7370842d58bff3081ee6cab2edafdcb411780d3a3d332b6088"
HERE = Path(__file__).parent
DONE = HERE / "names_model" / "version"

if DONE.exists() and DONE.read_text() == SHA256:
    print("names model: already here")
else:
    data = urllib.request.urlopen(URL, timeout=120).read()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise SystemExit("names model: the download does not match its hash")
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        tar.extractall(HERE, filter="data")
    DONE.write_text(SHA256)
    print("names model: downloaded")
