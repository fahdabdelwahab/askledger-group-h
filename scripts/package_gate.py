import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"

REQUIRED_FILES = [
    "gate/handler.py",
    "gate/validate_sql.py",
    "gate/athena_client.py",
    "gate/audit.py",
    "group_H/catalog/roles.yaml",
    "artifacts/warehouse_manifest.json",
]

REQUIREMENTS = ROOT / "gate/requirements.txt"


def main():
    missing = [
        relative
        for relative in REQUIRED_FILES
        if not (ROOT / relative).is_file()
    ]

    if not REQUIREMENTS.is_file():
        missing.append("gate/requirements.txt")

    if missing:
        raise SystemExit(
            "Missing required files:\n" + "\n".join(missing)
        )

    OUT.mkdir(parents=True, exist_ok=True)
    archive = OUT / "gate-lambda.zip"

    with tempfile.TemporaryDirectory(
        prefix="gate-build-", dir=OUT
    ) as temporary:
        package = Path(temporary) / "package"
        package.mkdir()

        # Download dependencies for the Lambda Linux runtime,
        # rather than the Mac used to build the package.
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--platform",
                "manylinux2014_x86_64",
                "--implementation",
                "cp",
                "--python-version",
                "3.12",
                "--only-binary=:all:",
                "--no-compile",
                "--target",
                str(package),
                "-r",
                str(REQUIREMENTS),
            ],
            check=True,
        )

        for relative in REQUIRED_FILES:
            destination = package / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((ROOT / relative).read_bytes())

        # Make gate importable as a Python package.
        (package / "gate/__init__.py").write_text(
            "", encoding="utf-8"
        )

        with zipfile.ZipFile(
            archive,
            mode="w",
            compression=zipfile.ZIP_DEFLATED,
            compresslevel=9,
        ) as bundle:
            for path in sorted(package.rglob("*")):
                if not path.is_file():
                    continue

                if "__pycache__" in path.parts:
                    continue

                if path.suffix == ".pyc":
                    continue

                relative = path.relative_to(package).as_posix()

                # Fixed ZIP metadata avoids unnecessary changes
                # when the packaged files remain identical.
                entry = zipfile.ZipInfo(
                    relative,
                    date_time=(2020, 1, 1, 0, 0, 0),
                )
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                entry.compress_type = zipfile.ZIP_DEFLATED

                bundle.writestr(entry, path.read_bytes())

        with zipfile.ZipFile(archive) as bundle:
            if bundle.testzip() is not None:
                raise RuntimeError("ZIP integrity check failed")

            names = set(bundle.namelist())
            for relative in REQUIRED_FILES:
                if relative not in names:
                    raise RuntimeError(
                        f"Missing ZIP entry: {relative}"
                    )

    digest = hashlib.sha256(archive.read_bytes()).hexdigest()

    manifest = {
        "zip_file": "out/gate-lambda.zip",
        "sha256": digest,
        "s3_key": f"lambda/sql-gate-{digest}.zip",
    }

    manifest_path = OUT / "gate-package-manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )

    print("\nLambda package: PASS")
    print("ZIP:", archive)
    print("Size:", archive.stat().st_size, "bytes")
    print("Package manifest:", manifest_path)
    print("No files uploaded to AWS.")


if __name__ == "__main__":
    main()