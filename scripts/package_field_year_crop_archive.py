import json
import os
import zipfile


EXPECTED_FILES = [
    "align_cdl_result.json",
    "aligned_cdl.metadata.json",
    "field_crop_counts.csv",
    "field_crop_counts.metadata.json",
    "geospatial_result.json",
    "field_year_crop_composition.csv",
    "field_year_dominant_crop.csv",
]


def parameter(input_doc, name, default=None):
    params = input_doc["work_item"].get("parameters", {})
    if name not in params:
        if default is not None:
            return default
        raise ValueError(f"missing work item parameter {name}")
    return params[name].get("value")


def require_safe_token(value, name):
    text = str(value)
    if not text or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_=-" for ch in text):
        raise ValueError(f"unsafe {name}: {value!r}")
    return text


def promoted_pair_file(data_dir, run_id, stage_index, step_index, pair_id_prefix, token, relative_name):
    token = require_safe_token(token, "pair token")
    work_item_id = f"{pair_id_prefix}-{token}"
    parts = [
        data_dir,
        "artifacts",
        run_id,
        f"stage-{int(stage_index):03d}",
        f"step-{int(step_index):03d}",
        work_item_id,
        "pairs",
        token,
        relative_name,
    ]
    path = os.path.abspath(os.path.join(*parts))
    data_root = os.path.abspath(data_dir)
    if os.path.commonpath([data_root, path]) != data_root:
        raise ValueError(f"pair artifact path escapes data dir: {path}")
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    return path


def artifact_path(relative_path):
    if not relative_path or relative_path.startswith("/") or "\\" in relative_path:
        raise ValueError(f"unsafe artifact path {relative_path!r}")
    root = os.path.abspath(os.environ["GOET_ARTIFACT_DIR"])
    path = os.path.abspath(os.path.join(root, *relative_path.split("/")))
    if os.path.commonpath([root, path]) != root:
        raise ValueError(f"artifact path escapes root: {relative_path}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def main():
    with open(os.environ["GOET_INPUT_JSON"], "r", encoding="utf-8") as handle:
        input_doc = json.load(handle)

    work_item = input_doc["work_item"]
    run_id = work_item["source"]["run_id"]
    data_dir = os.environ["GOET_DATA_DIR"]
    pair_records = parameter(input_doc, "pair_records")
    pair_id_prefix = parameter(input_doc, "pair_id_prefix", "field-year-crop-pair")
    pair_stage_index = int(parameter(input_doc, "pair_stage_index", 0))
    pair_step_index = int(parameter(input_doc, "pair_step_index", 0))

    archive_rel = "field-year-crop.zip"
    archive_path = artifact_path(archive_rel)
    manifest = {
        "schema": "landcore/field-year-crop-smoke/v1",
        "run_id": run_id,
        "pairs": [],
        "files": [],
    }

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for record in pair_records:
            tile = str(record[0])
            year = int(record[1])
            token = str(record[2])
            pair_prefix = f"tile={tile}/year={year}"
            manifest["pairs"].append({"tile": tile, "year": year, "token": token})
            for relative_name in EXPECTED_FILES:
                source = promoted_pair_file(
                    data_dir,
                    run_id,
                    pair_stage_index,
                    pair_step_index,
                    pair_id_prefix,
                    token,
                    relative_name,
                )
                archive_name = f"{pair_prefix}/{relative_name}"
                archive.write(source, archive_name)
                manifest["files"].append(archive_name)

        archive.writestr("manifest.json", json.dumps(manifest, indent=2, sort_keys=True) + "\n")

    with open(os.environ["GOET_OUTPUT_JSON"], "w", encoding="utf-8") as handle:
        json.dump({
            "archive": archive_rel,
            "pair_count": len(pair_records),
            "files": manifest["files"],
            "artifacts": [
                {
                    "name": "field_year_crop_archive",
                    "kind": "file",
                    "format": "zip",
                    "content_type": "application/zip",
                    "path": archive_rel,
                }
            ],
        }, handle, sort_keys=True)
        handle.write("\n")


if __name__ == "__main__":
    main()
