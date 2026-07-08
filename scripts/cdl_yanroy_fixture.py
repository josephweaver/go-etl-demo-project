import argparse
import csv
import json
import os
from collections import Counter, defaultdict


COMPOSITION_HEADER = [
    "field_id",
    "field_tile_id",
    "year",
    "crop_code",
    "crop_type",
    "field_pixel_count",
    "crop_pixel_count",
    "crop_fraction",
    "is_dominant_crop",
    "dominant_crop_code",
    "dominant_crop_type",
    "dominant_crop_fraction",
    "assignment_policy",
]

DOMINANT_HEADER = [
    "field_id",
    "field_tile_id",
    "year",
    "dominant_crop_code",
    "dominant_crop_type",
    "dominant_crop_fraction",
    "field_pixel_count",
    "assignment_status",
    "assignment_policy",
]


def read_grid(path):
    rows = []
    width = None
    with open(path, "r", encoding="utf-8", newline="") as handle:
        for row_number, raw_row in enumerate(csv.reader(handle), start=1):
            if not raw_row:
                continue
            try:
                row = [int(value.strip()) for value in raw_row]
            except ValueError as exc:
                raise ValueError(f"{path}:{row_number}: grid values must be integers") from exc
            if width is None:
                width = len(row)
                if width == 0:
                    raise ValueError(f"{path}: grid rows must not be empty")
            elif len(row) != width:
                raise ValueError(f"{path}:{row_number}: grid is not rectangular")
            rows.append(row)
    if not rows:
        raise ValueError(f"{path}: grid must contain at least one row")
    return rows


def read_lookup(path):
    lookup = {}
    with open(path, "r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"crop_code", "crop_type"}
        if not required.issubset(set(reader.fieldnames or [])):
            raise ValueError(f"{path}: lookup must include crop_code and crop_type")
        for row_number, row in enumerate(reader, start=2):
            code = int(row["crop_code"])
            crop_type = row["crop_type"].strip()
            if not crop_type:
                raise ValueError(f"{path}:{row_number}: crop_type is required")
            lookup[code] = crop_type
    if not lookup:
        raise ValueError(f"{path}: lookup must contain at least one crop code")
    return lookup


def read_policy(path):
    with open(path, "r", encoding="utf-8") as handle:
        policy = json.load(handle)
    name = str(policy.get("name", "")).strip()
    if not name:
        raise ValueError(f"{path}: policy name is required")
    if policy.get("method") != "dominant_share":
        raise ValueError(f"{path}: only dominant_share policy is supported")
    if policy.get("tie_policy") != "lowest_crop_code":
        raise ValueError(f"{path}: only lowest_crop_code tie_policy is supported")
    min_fraction = float(policy.get("min_dominant_fraction", 0))
    background = set(int(value) for value in policy.get("background_field_ids", []))
    background.update(int(value) for value in policy.get("nodata_field_ids", []))
    return {
        "name": name,
        "min_dominant_fraction": min_fraction,
        "background_field_ids": background,
    }


def validate_same_shape(left, right):
    if len(left) != len(right):
        raise ValueError("field grid and CDL grid must have the same row count")
    for index, (left_row, right_row) in enumerate(zip(left, right), start=1):
        if len(left_row) != len(right_row):
            raise ValueError(f"field grid and CDL grid differ at row {index}")


def format_fraction(value):
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return text if text else "0"


def compute_rows(field_grid, cdl_grid, lookup, policy, year, tile):
    validate_same_shape(field_grid, cdl_grid)

    counts = defaultdict(Counter)
    background = policy["background_field_ids"]
    for field_row, cdl_row in zip(field_grid, cdl_grid):
        for field_id, crop_code in zip(field_row, cdl_row):
            if field_id in background:
                continue
            if crop_code not in lookup:
                raise ValueError(f"crop code {crop_code} is missing from lookup")
            counts[field_id][crop_code] += 1

    composition_rows = []
    dominant_rows = []
    for field_id in sorted(counts):
        crop_counts = counts[field_id]
        field_count = sum(crop_counts.values())
        dominant_code, dominant_count = sorted(
            crop_counts.items(), key=lambda item: (-item[1], item[0])
        )[0]
        dominant_fraction = dominant_count / field_count
        assignment_status = (
            "assigned"
            if dominant_fraction >= policy["min_dominant_fraction"]
            else "unassigned_low_share"
        )
        dominant_type = lookup[dominant_code]
        dominant_fraction_text = format_fraction(dominant_fraction)

        dominant_rows.append([
            field_id,
            tile,
            year,
            dominant_code,
            dominant_type,
            dominant_fraction_text,
            field_count,
            assignment_status,
            policy["name"],
        ])

        for crop_code, crop_count in sorted(crop_counts.items(), key=lambda item: (-item[1], item[0])):
            crop_fraction = crop_count / field_count
            composition_rows.append([
                field_id,
                tile,
                year,
                crop_code,
                lookup[crop_code],
                field_count,
                crop_count,
                format_fraction(crop_fraction),
                "true" if crop_code == dominant_code and assignment_status == "assigned" else "false",
                dominant_code,
                dominant_type,
                dominant_fraction_text,
                policy["name"],
            ])

    return composition_rows, dominant_rows


def require_under_artifact_dir(path):
    artifact_dir = os.environ.get("GOET_ARTIFACT_DIR")
    if not artifact_dir:
        raise ValueError("GOET_ARTIFACT_DIR is required")
    artifact_root = os.path.abspath(artifact_dir)
    candidate = os.path.abspath(path)
    if os.path.commonpath([artifact_root, candidate]) != artifact_root:
        raise ValueError(f"output path must be under GOET_ARTIFACT_DIR: {path}")


def write_csv(path, header, rows):
    require_under_artifact_dir(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cdl", required=True)
    parser.add_argument("--fields", required=True)
    parser.add_argument("--lookup", required=True)
    parser.add_argument("--policy", required=True)
    parser.add_argument("--year", required=True, type=int)
    parser.add_argument("--tile", required=True)
    parser.add_argument("--composition-out", required=True)
    parser.add_argument("--dominant-out", required=True)
    args = parser.parse_args()

    field_grid = read_grid(args.fields)
    cdl_grid = read_grid(args.cdl)
    lookup = read_lookup(args.lookup)
    policy = read_policy(args.policy)
    composition_rows, dominant_rows = compute_rows(
        field_grid, cdl_grid, lookup, policy, args.year, args.tile
    )

    write_csv(args.composition_out, COMPOSITION_HEADER, composition_rows)
    write_csv(args.dominant_out, DOMINANT_HEADER, dominant_rows)

    with open(os.environ["GOET_OUTPUT_JSON"], "w", encoding="utf-8") as handle:
        json.dump({
            "result": "ok",
            "year": args.year,
            "tile": args.tile,
            "assignment_policy": policy["name"],
            "artifacts": [
                {
                    "name": "field_cdl_composition_tile",
                    "kind": "file",
                    "format": "csv",
                    "path": "field_cdl_composition.csv",
                },
                {
                    "name": "field_dominant_crop_tile",
                    "kind": "file",
                    "format": "csv",
                    "path": "field_dominant_crop.csv",
                },
            ],
        }, handle)


if __name__ == "__main__":
    main()
