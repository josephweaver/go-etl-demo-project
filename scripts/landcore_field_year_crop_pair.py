import csv
import json
import os
import shutil
import subprocess
import sys


PIXEL_ACRES_30M = 900.0 / 4046.8564224


def parameter(input_doc, name, default=None):
    params = input_doc["work_item"].get("parameters", {})
    if name not in params:
        if default is not None:
            return default
        raise ValueError(f"missing work item parameter {name}")
    return params[name].get("value")


def asset_by_binding(path):
    with open(path, "r", encoding="utf-8") as handle:
        manifest = json.load(handle)
    return {asset["binding_name"]: asset for asset in manifest["assets"]}


def require_artifact_relative(path):
    if not path or path.startswith("/") or "\\" in path:
        raise ValueError(f"unsafe artifact path {path!r}")
    parts = path.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ValueError(f"unsafe artifact path {path!r}")
    return path


def artifact_path(relative_path):
    relative_path = require_artifact_relative(relative_path)
    root = os.environ["GOET_ARTIFACT_DIR"]
    path = os.path.abspath(os.path.join(root, *relative_path.split("/")))
    root_abs = os.path.abspath(root)
    if os.path.commonpath([root_abs, path]) != root_abs:
        raise ValueError(f"artifact path escapes root: {relative_path}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def read_counts(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"field_id", "crop_id", "count"}
        if not required.issubset(set(reader.fieldnames or [])):
            raise ValueError(f"{path}: expected field_id,crop_id,count columns")
        rows = []
        for row in reader:
            rows.append({
                "field_id": int(row["field_id"]),
                "crop_id": int(row["crop_id"]),
                "count": int(row["count"]),
            })
    return rows


def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def summarize_counts(counts, tile, year):
    by_field = {}
    for row in counts:
        field_id = row["field_id"]
        crop_id = row["crop_id"]
        count = row["count"]
        by_field.setdefault(field_id, {})
        by_field[field_id][crop_id] = by_field[field_id].get(crop_id, 0) + count

    composition = []
    dominant = []
    for field_id in sorted(by_field):
        crop_counts = by_field[field_id]
        total = sum(crop_counts.values())
        dominant_crop, dominant_count = sorted(crop_counts.items(), key=lambda item: (-item[1], item[0]))[0]
        dominant_fraction = dominant_count / total if total else 0.0
        for crop_id, count in sorted(crop_counts.items()):
            fraction = count / total if total else 0.0
            composition.append([
                field_id,
                tile,
                year,
                crop_id,
                count,
                total,
                f"{fraction:.8f}",
                f"{count * PIXEL_ACRES_30M:.6f}",
                "true" if crop_id == dominant_crop else "false",
                dominant_crop,
                f"{dominant_fraction:.8f}",
            ])
        dominant.append([
            field_id,
            tile,
            year,
            dominant_crop,
            dominant_count,
            total,
            f"{dominant_fraction:.8f}",
            f"{dominant_count * PIXEL_ACRES_30M:.6f}",
        ])
    return composition, dominant


def run_geospatial(executable, request_path, response_path):
    command = [executable, "--request", request_path, "--response", response_path]
    completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if completed.returncode != 0:
        sys.stderr.write(completed.stdout)
        sys.stderr.write(completed.stderr)
        raise RuntimeError(f"goet-geospatial failed with exit code {completed.returncode}")


def run_geospatial_with_artifact_root(executable, request_path, result_rel, temp_name):
    response_path = artifact_path(temp_name)
    run_geospatial(executable, request_path, response_path)
    result_path = artifact_path(result_rel)
    shutil.move(response_path, result_path)


def write_geospatial_request(path, request):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(request, handle, indent=2, sort_keys=True)
        handle.write("\n")


def main():
    with open(os.environ["GOET_INPUT_JSON"], "r", encoding="utf-8") as handle:
        input_doc = json.load(handle)

    tile = str(parameter(input_doc, "tile"))
    year = int(parameter(input_doc, "year"))
    token = str(parameter(input_doc, "pair_token"))
    executable = str(parameter(input_doc, "geospatial_executable", "/goetl/goet-geospatial"))

    assets = asset_by_binding(os.environ["GOET_DATA_ASSETS_JSON"])
    field_dir = assets["field_segments"]["local_path"]
    field_raster = os.path.join(field_dir, "field_segments")
    cdl_raster = assets["cdl_raster"]["local_path"]

    pair_dir = f"pairs/{token}"
    aligned_cdl_rel = f"{pair_dir}/aligned_cdl.tif"
    aligned_cdl_metadata_rel = f"{pair_dir}/aligned_cdl.metadata.json"
    alignment_result_rel = f"{pair_dir}/align_cdl_result.json"
    counts_rel = f"{pair_dir}/field_crop_counts.csv"
    metadata_rel = f"{pair_dir}/field_crop_counts.metadata.json"
    result_rel = f"{pair_dir}/geospatial_result.json"
    composition_rel = f"{pair_dir}/field_year_crop_composition.csv"
    dominant_rel = f"{pair_dir}/field_year_dominant_crop.csv"

    alignment_request = {
        "api_version": "goet.geospatial/v1alpha1",
        "kind": "GeospatialOperationRequest",
        "operation": "align_to_grid",
        "inputs": {
            "source_raster": {"path": cdl_raster, "band": 1, "nodata": 0},
        },
        "outputs": {
            "raster_tif": aligned_cdl_rel,
            "metadata_json": aligned_cdl_metadata_rel,
        },
        "options": {
            "like_raster": field_raster,
            "resampling": "nearest",
        },
    }

    alignment_request_path = os.path.join(os.environ["GOET_WORK_DIR"], "align-cdl-request.json")
    write_geospatial_request(alignment_request_path, alignment_request)
    run_geospatial_with_artifact_root(executable, alignment_request_path, alignment_result_rel, f"{token}-align-response.json")

    request = {
        "api_version": "goet.geospatial/v1alpha1",
        "kind": "GeospatialOperationRequest",
        "operation": "raster_pair_value_counts",
        "inputs": {
            "field_raster": {"path": field_raster, "band": 1, "nodata": 0},
            "value_raster": {"path": artifact_path(aligned_cdl_rel), "band": 1, "nodata": 0},
        },
        "outputs": {
            "counts_csv": counts_rel,
            "metadata_json": metadata_rel,
        },
        "options": {
            "require_aligned_grid": True,
            "chunk_rows": 1024,
            "field_dtype": "int32",
            "value_dtype": "byte",
        },
    }

    request_path = os.path.join(os.environ["GOET_WORK_DIR"], "geospatial-request.json")
    write_geospatial_request(request_path, request)

    run_geospatial_with_artifact_root(executable, request_path, result_rel, f"{token}-pair-count-response.json")

    counts_path = artifact_path(counts_rel)
    counts = read_counts(counts_path)
    composition, dominant = summarize_counts(counts, tile, year)

    write_csv(
        artifact_path(composition_rel),
        [
            "field_id",
            "tile",
            "year",
            "crop_code",
            "crop_pixel_count",
            "field_pixel_count",
            "crop_fraction",
            "crop_acres_30m",
            "is_dominant_crop",
            "dominant_crop_code",
            "dominant_crop_fraction",
        ],
        composition,
    )
    write_csv(
        artifact_path(dominant_rel),
        [
            "field_id",
            "tile",
            "year",
            "dominant_crop_code",
            "dominant_crop_pixel_count",
            "field_pixel_count",
            "dominant_crop_fraction",
            "dominant_crop_acres_30m",
        ],
        dominant,
    )

    with open(os.environ["GOET_OUTPUT_JSON"], "w", encoding="utf-8") as handle:
        json.dump({
            "tile": tile,
            "year": year,
            "pair_token": token,
            "count_rows": len(counts),
            "composition_rows": len(composition),
            "dominant_rows": len(dominant),
            "artifacts": [
                {"name": "field_crop_counts", "kind": "file", "format": "csv", "path": counts_rel},
                {"name": "field_crop_counts_metadata", "kind": "file", "format": "json", "path": metadata_rel},
                {"name": "geospatial_result", "kind": "file", "format": "json", "path": result_rel},
                {"name": "aligned_cdl", "kind": "raster", "format": "geotiff", "path": aligned_cdl_rel},
                {"name": "aligned_cdl_metadata", "kind": "file", "format": "json", "path": aligned_cdl_metadata_rel},
                {"name": "alignment_result", "kind": "file", "format": "json", "path": alignment_result_rel},
                {"name": "field_year_crop_composition", "kind": "file", "format": "csv", "path": composition_rel},
                {"name": "field_year_dominant_crop", "kind": "file", "format": "csv", "path": dominant_rel},
            ],
        }, handle, sort_keys=True)
        handle.write("\n")


if __name__ == "__main__":
    main()
