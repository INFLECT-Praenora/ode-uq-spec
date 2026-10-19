#!/usr/bin/env python3
"""Validate an ODE-UQ project. Requires jsonschema (`pip install jsonschema`)."""
from pathlib import Path
import csv, json, sys
try:
    from jsonschema import Draft202012Validator
except ImportError:
    raise SystemExit("Install dependency: pip install jsonschema")

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = {
    "project": ROOT / "schemas/project.schema.json",
    "model": ROOT / "schemas/model.schema.json",
    "simulation": ROOT / "schemas/simulation.schema.json",
    "target": ROOT / "schemas/target.schema.json",
    "parameterization": ROOT / "schemas/parameterization.schema.json",
    "run": ROOT / "schemas/run.schema.json",
    "result": ROOT / "schemas/result.schema.json",
}

def load(path):
    with path.open(encoding="utf-8") as f: return json.load(f)

def validate_json(doc, kind, path):
    schema = load(SCHEMAS[kind])
    errors = sorted(Draft202012Validator(schema).iter_errors(doc), key=lambda e:list(e.path))
    for e in errors:
        print(f"ERROR {path}:/{'/'.join(map(str, e.path))}: {e.message}")
    return len(errors)

def main():
    manifest = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT/'examples/project.json').resolve()
    project = load(manifest)
    errors = validate_json(project, "project", manifest)
    base = manifest.parent
    loaded = {}
    for plural, kind in [("models", "model"), ("simulations", "simulation"), ("targets", "target"), ("parameterizations", "parameterization"), ("runs", "run"), ("results", "result")]:
        for r in project.get(plural, []):
            p = (base / r["href"]).resolve()
            doc = load(p)
            errors += validate_json(doc, kind, p)
            if doc.get("id") != r["id"]:
                print(f"ERROR {p}: referenced id {r['id']} differs from document id {doc.get('id')}")
                errors += 1
            loaded[(kind, doc.get("id"))] = (p, doc)
    model_ids = {x[1] for x in loaded if x[0] == "model"}
    simulation_ids = {x[1] for x in loaded if x[0] == "simulation"}
    target_ids = {x[1] for x in loaded if x[0] == "target"}
    for (kind, _), (p, d) in loaded.items():
        if kind == "parameterization":
            if d["model_id"] not in model_ids:
                print(f"ERROR {p}: unknown model_id")
                errors += 1
            if d["simulation_id"] not in simulation_ids:
                print(f"ERROR {p}: unknown simulation_id")
                errors += 1
            if d["target_id"] not in target_ids:
                print(f"ERROR {p}: unknown target_id")
                errors += 1
        if kind == "model":
            states = {s['id'] for s in d['states']}
            if set(d['odes']) != states:
                print(f"ERROR {p}: odes keys must exactly match state ids")
                errors += 1
        if kind == "simulation":
            if d["model_id"] not in model_ids:
                print(f"ERROR {p}: unknown model_id")
                errors += 1
            else:
                model = loaded[("model", d["model_id"])][1]
                states = {x["id"] for x in model["states"]}
                inputs = {x["id"] for x in model.get("inputs",[])}
                if set(d["initial_conditions"]) != states:
                    print(f"ERROR {p}: initial_conditions keys must exactly match model state ids")
                    errors += 1
                if {x["input_id"] for x in d["inputs"]} != inputs:
                    print(f"ERROR {p}: inputs must exactly realize model input ids")
                    errors += 1
        if kind == "target":
            data = (p.parent / d['data']['href']).resolve()
            with data.open(encoding='utf-8', newline='') as f:
                reader = csv.DictReader(f, delimiter=d.get('dialect', {}).get('delimiter', ','))
                headers = set(reader.fieldnames or [])
                required = {d['columns'][k] for k in ('series_id', 'variable_id', 'time', 'value')}
                if not required <= headers:
                    print(f"ERROR {data}: missing required columns {required-headers}")
                    errors += 1
                varids = {v['id'] for v in d['variables']}
                for i, row in enumerate(reader, 2):
                    if row[d['columns']['variable_id']] not in varids:
                        print(f"ERROR {data}:{i}: unknown variable_id")
                        errors += 1
                    try: 
                        float(row[d['columns']['time']])
                    except ValueError:
                        print(f"ERROR {data}:{i}: time is not numeric")
                        errors += 1
    if errors:
        print(f"FAILED with {errors} error(s)")
        return 1
    print("OK: project passed schema and basic reference checks")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
