#!/usr/bin/env python3

import hashlib
import json
import os
import sys
import zipfile


def main() -> int:
    output_path = os.environ.get("GOET_OUTPUT_JSON", "").strip()
    artifact_dir = os.environ.get("GOET_ARTIFACT_DIR", "").strip()
    if not output_path:
        print("GOET_OUTPUT_JSON is required", file=sys.stderr)
        return 1
    if not artifact_dir:
        print("GOET_ARTIFACT_DIR is required", file=sys.stderr)
        return 1

    archive_name = "goetl-publish-smoke.zip"
    archive_path = os.path.join(artifact_dir, archive_name)
    entries = {
        "2000.txt": "goetl publish smoke 2000\n",
        "2001.txt": "goetl publish smoke 2001\n",
        "2002.txt": "goetl publish smoke 2002\n",
    }

    try:
        os.makedirs(artifact_dir, exist_ok=True)
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name in sorted(entries):
                info = zipfile.ZipInfo(name)
                info.date_time = (2026, 1, 1, 0, 0, 0)
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, entries[name])
        with open(archive_path, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        print(f"failed to create archive: {exc}", file=sys.stderr)
        return 1

    result = {
        "status": "ok",
        "archive": archive_name,
        "entries": sorted(entries),
        "artifacts": [
            {
                "name": "publish_smoke_archive",
                "kind": "file",
                "path": archive_name,
                "content_type": "application/zip",
                "size_bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        ],
    }
    try:
        with open(output_path, "w", encoding="utf-8") as handle:
            json.dump(result, handle, indent=2, sort_keys=True)
            handle.write("\n")
    except OSError as exc:
        print(f"failed to write output JSON: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
