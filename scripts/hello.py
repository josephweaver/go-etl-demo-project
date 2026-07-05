#!/usr/bin/env python3

import json
import os
import sys


def main() -> int:
    output_path = os.environ.get("GOET_OUTPUT_JSON", "").strip()
    if not output_path:
        print("GOET_OUTPUT_JSON is required", file=sys.stderr)
        return 1

    input_keys = []
    input_path = os.environ.get("GOET_INPUT_JSON", "").strip()
    if input_path:
        try:
            with open(input_path, "r", encoding="utf-8") as handle:
                raw_input = handle.read().strip()
            if raw_input:
                input_document = json.loads(raw_input)
                if isinstance(input_document, dict):
                    input_keys = sorted(input_document.keys())
        except FileNotFoundError:
            input_keys = []
        except json.JSONDecodeError as exc:
            print(f"failed to decode GOET_INPUT_JSON: {exc}", file=sys.stderr)
            return 1
        except OSError as exc:
            print(f"failed to read GOET_INPUT_JSON: {exc}", file=sys.stderr)
            return 1

    result = {
        "status": "ok",
        "message": "python hello fixture completed",
        "operation": "scripts/hello.py",
        "observed_input_keys": input_keys,
        "support_input_exists": os.path.exists("data/input.json"),
    }

    try:
        with open(output_path, "w", encoding="utf-8") as handle:
            json.dump(result, handle, indent=2, sort_keys=True)
            handle.write("\n")
    except OSError as exc:
        print(f"failed to write GOET_OUTPUT_JSON: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
