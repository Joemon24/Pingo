"""Install pinned scanners using only Python's standard library."""
import argparse
import hashlib
import io
import os
from pathlib import Path
import platform
import shutil
import tarfile
import tempfile
from urllib.request import urlopen

TOOLS = {
    "trivy": {
        "repo": "aquasecurity/trivy", "version": "0.77.0",
        "archives": {
            "linux-x64": ("trivy_0.77.0_Linux-64bit.tar.gz", "c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6"),
            "linux-arm64": ("trivy_0.77.0_Linux-ARM64.tar.gz", "fd74c0251b136a68532f1cdbe38c3a52c2da1b4f11b0b81f643babfbc36ca595"),
            "darwin-arm64": ("trivy_0.77.0_macOS-ARM64.tar.gz", "83a0ed9b360e31c07b9bdfed3dadea01136f83fbe3b7f6f57112b2aa033783c5"),
        },
    },
    "gitleaks": {
        "repo": "gitleaks/gitleaks", "version": "8.30.1",
        "archives": {
            "linux-x64": ("gitleaks_8.30.1_linux_x64.tar.gz", "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb"),
            "linux-arm64": ("gitleaks_8.30.1_linux_arm64.tar.gz", "e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080"),
            "darwin-arm64": ("gitleaks_8.30.1_darwin_arm64.tar.gz", "b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5"),
        },
    },
}


def platform_name():
    machine = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(platform.machine().lower())
    return f"{platform.system().lower()}-{machine}"


def install(name, destination="tools.tmp"):
    if name not in TOOLS:
        raise ValueError("Unknown CI tool")
    tool = TOOLS[name]
    entry = tool["archives"].get(platform_name())
    if entry is None:
        raise ValueError("Unsupported scanner platform")
    archive, expected = entry
    url = f"https://github.com/{tool['repo']}/releases/download/v{tool['version']}/{archive}"
    with urlopen(url, timeout=60) as response:
        payload = response.read()
    if hashlib.sha256(payload).hexdigest() != expected:
        raise ValueError("Scanner checksum mismatch")
    directory = Path(destination).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as bundle:
            member = bundle.getmember(name)
            if not member.isfile():
                raise ValueError("Scanner archive member must be a regular file")
            # Extract only the expected binary, never paths or links from the archive.
            with bundle.extractfile(member) as source, tempfile.NamedTemporaryFile(dir=directory, delete=False) as output:
                temporary = Path(output.name)
                shutil.copyfileobj(source, output)
        temporary.chmod(0o755)
        os.replace(temporary, directory / name)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    print(f"Installed {name} {tool['version']}; SHA-256 verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=TOOLS)
    parser.add_argument("destination", nargs="?", default="tools.tmp")
    args = parser.parse_args()
    try:
        install(args.tool, args.destination)
    except Exception:
        parser.exit(1, "Scanner installation failed; download, checksum and extraction must all succeed.\n")
