"""Populate a source checkout with the versioned data package from GitHub Releases."""
from pathlib import Path
import hashlib
import tempfile
import urllib.request
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
BASE = 'https://github.com/winnieks7/urban-drone-continuous-quiet/releases/download/v1.0.0/'


def main():
    with tempfile.TemporaryDirectory(prefix='continuous-quiet-') as tmp:
        archive = Path(tmp) / 'Code_and_Data.zip'
        with urllib.request.urlopen(BASE + 'SHA256SUMS.txt', timeout=60) as response:
            checks = response.read().decode()
        expected = next(line.split()[0] for line in checks.splitlines()
                        if line.split()[-1] == 'Code_and_Data.zip')
        print('Downloading the v1.0.0 code and data package...', flush=True)
        urllib.request.urlretrieve(BASE + 'Code_and_Data.zip', archive)
        assert hashlib.sha256(archive.read_bytes()).hexdigest() == expected, 'Download checksum mismatch'
        pending = []
        with ZipFile(archive) as source:
            for item in source.infolist():
                if item.is_dir():
                    continue
                parts = Path(item.filename).parts
                assert parts[0] == ROOT.name or parts[0] == 'urban-drone-continuous-quiet'
                relative = Path(*parts[1:])
                assert not relative.is_absolute() and '..' not in relative.parts
                target = ROOT / relative
                payload = source.read(item)
                if target.exists():
                    if target.read_bytes() != payload:
                        raise RuntimeError(f'Local file differs from v1.0.0: {relative}; use a clean v1.0.0 checkout.')
                else:
                    pending.append((target, payload))
            for target, payload in pending:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(payload)
        print(f'Added {len(pending)} files. Run: python reproduce.py verify', flush=True)


if __name__ == '__main__':
    main()
