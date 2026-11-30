#!/usr/bin/env python3
"""Validate an ODE-UQ project. Requires jsonschema, python-libsbml, and antimony (`uv sync`)."""
from pathlib import Path
import csv, hashlib, json, re, sys
try:
    import antimony, libsbml
    from jsonschema import Draft202012Validator
except ImportError:
    raise SystemExit("Install dependencies: uv sync (or pip install jsonschema python-libsbml antimony)")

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
KINDS = [("models", "model"), ("simulations", "simulation"), ("targets", "target"),
         ("parameterizations", "parameterization"), ("runs", "run"), ("results", "result")]
# Result CSV formats (§11) by result artifact role, as column -> cell rule: "run" is the result's run_id,
# "param"/"var" a known parameter/variable ID, "int"/"num" must parse, "scale" is natural or transformed,
# "" is unchecked; "?" allows an empty cell.
RESULT_CSVS = {
    "parameter_draws": {"run_id": "run", "chain": "int?", "draw": "int?", "parameter_id": "param", "scope_id": "",
                        "value": "num", "scale": "scale", "weight": "num?"},
    "predictive_draws": {"run_id": "run", "draw": "int?", "series_id": "", "variable_id": "var", "time": "num",
                         "prediction_kind": "", "value": "num", "unit": ""},
    "diagnostics": {"run_id": "run", "diagnostic_id": "", "parameter_id": "param?", "scope_id": "", "value": "num",
                    "threshold": "num?", "status": ""},
}
# Parameterization parameter source for observation-noise parameters that the model does not declare.
OBSERVATION_ERROR = "observation_error"
# A href with a URI scheme (https:, s3:, doi:, ...) is remote and not checked; one-letter "schemes" are drive letters.
REMOTE_HREF = re.compile(r"[A-Za-z][A-Za-z0-9+.-]+:")
NUMBER = re.compile(r"[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?")
# Expressions (§5.1) are core SBML Level 3 infix math: log(x) is ambiguous (libSBML reads log10, Antimony ln),
# numbers carry no units, and distrib functions and case-insensitive built-in names are not core SBML.
L3 = libsbml.L3ParserSettings()
L3.setParseLog(libsbml.L3P_PARSE_LOG_AS_ERROR)
L3.setParseUnits(False)
L3.setParseL3v2Functions(True)
L3.setParsePackageMath(libsbml.EM_DISTRIB, False)
L3.setComparisonCaseSensitivity(True)
# Expression nodes ODE-UQ rejects: calls of functions SBML does not define, delay, and rateOf.
REJECTED_MATH = (libsbml.AST_FUNCTION, libsbml.AST_FUNCTION_DELAY, libsbml.AST_FUNCTION_RATE_OF)
# A model source that uses this csymbol is a delay equation, not an ODE system (§5).
DELAY = "http://www.sbml.org/sbml/symbols/delay"
# Antimony comments and strings, which may mention `import` without importing.
ANTIMONY_TEXT = re.compile(r'(//|#)[^\n]*|/\*.*?\*/|```.*?```|"(?:[^"\\\n]|\\.)*"', re.S)
SOURCES = {}  # model document path -> source_symbols() of its source, or None if it is unusable
# Bound violations are warnings: at most this many are printed per variable, the rest are counted.
MAX_BOUND_WARNINGS = 5
error_count = 0
warning_count = 0


def error(path, loc, msg):
    """Report a problem at JSON pointer or CSV line `loc` of `path`, or with the whole file if loc is None."""
    global error_count
    error_count += 1
    where = path if loc is None else f"{path}:{loc}"
    print(f"ERROR {where}: {msg}")


def warning(path, loc, msg, show=True):
    """Report a problem like error(), but it does not fail validation. With show=False it is only counted."""
    global warning_count
    warning_count += 1
    if show:
        print(f"WARNING {path if loc is None else f'{path}:{loc}'}: {msg}")


def ptr(*parts):
    return "".join("/" + str(x).replace("~", "~0").replace("/", "~1") for x in parts) or "/"


def load(path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def validate_json(doc, kind, path):
    schema = load(SCHEMAS[kind])
    errors = sorted(Draft202012Validator(schema).iter_errors(doc), key=lambda e: list(e.path))
    for e in errors:
        error(path, ptr(*e.path), e.message)
    return not errors


def ids(items):
    return {x["id"] for x in items}


def is_number(s, integral=False):
    """Whether CSV cell `s` is a finite decimal number (with an integer value, if `integral`)."""
    return isinstance(s, str) and NUMBER.fullmatch(s) is not None and (not integral or float(s).is_integer())


def check_file(path, loc, ref):
    """Resolve the href of `ref` (the object at pointer `loc` in `path`) and verify any declared sha256.
    Return the file, or None if it is remote, missing, or unreadable."""
    if REMOTE_HREF.match(ref["href"]):
        return None
    f = (path.parent / ref["href"]).resolve()
    if not f.is_file():
        error(path, ptr(*loc, "href"), f"file not found: {f}")
        return None
    if "sha256" in ref:
        digest = hashlib.sha256()
        try:
            with f.open("rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""): digest.update(chunk)
        except OSError as e:
            error(f, None, f"cannot read file: {e.strerror}")
            return None
        if digest.hexdigest() != ref["sha256"].lower():
            error(path, ptr(*loc, "sha256"), f"sha256 does not match {f} (actual {digest.hexdigest()})")
    return f


def check_csv(path, columns, check_row, delimiter=",", quotechar='"'):
    """Require `columns` in the header of CSV `path`, then call check_row(line, row) on each row.
    The file is read as UTF-8 with a header row; the schema allows no other encoding or header setting."""
    try:
        with path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f, delimiter=delimiter, quotechar=quotechar)
            missing = [c for c in columns if c not in (reader.fieldnames or [])]
            if missing:
                error(path, None, f"missing required columns {missing}")
                return
            for row in reader:
                check_row(reader.line_num, row)
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        error(path, None, f"cannot read CSV: {e}")


def get(docs, kind, doc_id):
    """The schema-valid `kind` document with this ID, or None."""
    p, d, ok = docs.get((kind, doc_id), (None, None, False))
    return d if ok else None


def lookup(docs, p, d, field, kind):
    """Report d[field] if no `kind` has that ID; return the referenced document if it is schema-valid."""
    if (kind, d[field]) not in docs:
        error(p, ptr(field), f"unknown {field} {d[field]!r}")
    return get(docs, kind, d[field])


def parameter_ids(pz):
    """IDs that results may report for parameterization `pz`."""
    return ids(pz["parameters"]) | ids(pz.get("initial_conditions", [])) | ids(pz.get("derived_quantities", []))


def check_expr(p, loc, s):
    """Report string `s` at pointer `loc` in `p` unless it is core SBML Level 3 infix math (§5.1)."""
    if not isinstance(s, str):
        return
    ast = libsbml.parseL3FormulaWithSettings(s, L3)
    if ast is None:
        error(p, ptr(*loc), f"cannot parse expression {s!r}: {' '.join(libsbml.getLastParseL3Error().split())}")
        return
    nodes = [ast]
    while nodes:
        n = nodes.pop()
        if n.getType() in REJECTED_MATH:
            error(p, ptr(*loc), f"function {n.getName()!r} is not allowed in {s!r}")
        nodes.extend(n.getChild(i) for i in range(n.getNumChildren()))


def model_source(p, d):
    """Symbol classes of the source of model `d` (the document at `p`), loaded once; None if it is unusable."""
    if p not in SOURCES:
        SOURCES[p] = load_source(p, d["source"])
    return SOURCES[p]


def load_source(p, s):
    """Read model source `s` of `p`, translating Antimony, and check it (§5). Return its source_symbols(),
    or None if it is remote or has errors."""
    f = check_file(p, ("source",), s)
    if not f:
        return None
    try:
        text = f.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        error(f, None, f"cannot read file: {e}")
        return None
    before, where = error_count, ""
    if s["format"] == "antimony":
        if re.search(r"(?i)\bimport\b", ANTIMONY_TEXT.sub(" ", text)):  # libAntimony would open the imported file
            error(f, None, "Antimony sources must be self-contained (import is not allowed)")
            return None
        antimony.clearPreviousLoads()
        _main = antimony.loadAntimonyString(text) >= 0 and antimony.getMainModuleName()
        text, where = _main and antimony.getSBMLString(_main), "translated SBML: "
        if not text:
            try:
                why = " ".join((antimony.getLastError() or "no model").split())
            except UnicodeDecodeError:  # libAntimony quoted part of a non-ASCII character
                why = "error near a non-ASCII character"
            error(f, None, f"cannot translate Antimony: {why}")
            return None
    elif "<!DOCTYPE" in text:
        error(f, None, "DOCTYPE declarations are not allowed in model sources")
        return None
    doc = libsbml.readSBMLFromString(text)
    doc.checkConsistency()
    for i in range(doc.getNumErrors()):
        e = doc.getError(i)
        if e.isError() or e.isFatal():
            error(f, None if where else e.getLine() or None, where + " ".join(e.getMessage().split()))
    m = doc.getModel()
    if m is None:
        if error_count == before:
            error(f, None, "source has no model")
        return None
    if doc.getLevel() != 3:
        error(f, None, f"source is SBML Level {doc.getLevel()}, not Level 3")
        return None
    ns = doc.getNamespaces()
    for uri in (ns.getURI(i) for i in range(ns.getNumNamespaces())):
        if not uri.endswith("/core") and doc.getPackageRequired(uri):
            error(f, None, f"source requires SBML package {uri.rstrip('/').split('/')[-2]!r}")
    if any(r.isAlgebraic() for r in m.getListOfRules()):
        error(f, None, "algebraic rules are not allowed (the source must define an ODE system)")
    if DELAY in text:
        error(f, None, "delay is not allowed (the source must define an ODE system)")
    for r in m.getListOfReactions():
        if r.isSetFast() and r.getFast():
            error(f, None, f"reaction {r.getId()!r} is fast; fast reactions are not allowed")
        if not (r.isSetKineticLaw() and r.getKineticLaw().isSetMath()):
            error(f, None, f"reaction {r.getId()!r} has no kinetic law")
    return None if error_count > before else source_symbols(m)


def has_value(x):
    """Whether source compartment, species, parameter, or species reference `x` sets its own value."""
    return any(getattr(x, a, lambda: False)()
               for a in ("isSetSize", "isSetInitialAmount", "isSetInitialConcentration", "isSetValue", "isSetStoichiometry"))


def source_symbols(m):
    """Sets of the symbols of libSBML model `m` that ODE-UQ documents may name, by class (§5)."""
    rules, species = list(m.getListOfRules()), list(m.getListOfSpecies())
    refs = [x for r in m.getListOfReactions() for x in (*r.getListOfReactants(), *r.getListOfProducts())]
    valued = {x.getId(): x
              for x in (*m.getListOfCompartments(), *species, *m.getListOfParameters(), *refs) if x.getId()}
    ruled = {r.getVariable() for r in rules}
    reacting = {x.getSpecies() for x in refs}
    states = {r.getVariable() for r in rules if r.isRate()} | {
        s.getId() for s in species if s.getId() in reacting and not (s.getConstant() or s.getBoundaryCondition())}
    settable = set(valued) - states - ruled
    assigned = {a.getVariable() for e in m.getListOfEvents() for a in e.getListOfEventAssignments()}
    initial = {a.getSymbol() for a in m.getListOfInitialAssignments()}
    return {"states": states, "parameters": settable,
            "inputs": {x.getId() for x in m.getListOfParameters() if not x.getConstant()} - ruled - assigned,
            "symbols": set(valued) | {r.getId() for r in m.getListOfReactions()},
            "unvalued": {i for i in settable - initial if not has_value(valued[i])},
            "events": {e.getId() for e in m.getListOfEvents() if e.isSetId()}}


def check_model(p, d, docs, project):
    src = model_source(p, d)
    if not src:
        return
    if ids(d["states"]) != src["states"]:
        error(p, ptr("states"), f"state ids must be exactly the source's ODE states {sorted(src['states'])}")
    for key, allowed, what in (
            ("parameters", src["parameters"], "a settable source symbol (not a state or rule variable)"),
            ("outputs", src["symbols"], "a source symbol")
    ):
        for i, x in enumerate(d[key]):
            if x["id"] not in allowed:
                error(p, ptr(key, i, "id"), f"{x['id']!r} is not {what}")
    unset = src["unvalued"] - ids(d["parameters"]) - src["inputs"]
    if unset:
        error(p, ptr("parameters"),
              f"source symbols without values must be model parameters or source inputs: {sorted(unset)}")


def check_simulation(p, d, docs, project):
    for key in ("initial_conditions", "parameter_values"):
        for k, v in d[key].items():
            check_expr(p, (key, k), v)
    for i, x in enumerate(d["inputs"]):
        if "href" in x:
            check_file(p, ("inputs", i), x)
        check_expr(p, ("inputs", i, "expression"), x.get("expression"))
    model = lookup(docs, p, d, "model_id", "model")
    if not model:
        return
    states, params, outputs = ids(model["states"]), ids(model["parameters"]), ids(model["outputs"])
    src = model_source(docs[("model", d["model_id"])][0], model)
    if set(d["initial_conditions"]) != states:
        error(p, ptr("initial_conditions"), "initial_conditions keys must exactly match model state ids")
    for i, x in enumerate(d["inputs"]):
        if src and x["input_id"] not in src["inputs"]:
            error(p, ptr("inputs", i, "input_id"),
                  f"{x['input_id']!r} is not a non-constant source parameter that no rule or event assigns")
        elif x["input_id"] in params:
            error(p, ptr("inputs", i, "input_id"), f"{x['input_id']!r} is a model parameter; set it in parameter_values")
    for k in d["parameter_values"]:
        if k not in params:
            error(p, ptr("parameter_values", k), f"unknown model parameter {k!r}")
    for i, q in enumerate(d["output"].get("quantities", [])):
        if q not in outputs | states:
            error(p, ptr("output", "quantities", i), f"unknown model output or state {q!r}")
    if src:
        for k in sorted(src["unvalued"] - set(d["parameter_values"]) - {x["input_id"] for x in d["inputs"]}):
            error(p, ptr("parameter_values"), f"source symbol {k!r} has no value; the simulation must set it")
        for i, e in enumerate(d.get("events_enabled", [])):
            if e not in src["events"]:
                error(p, ptr("events_enabled", i), f"unknown model event {e!r}")
    unit = d["time_domain"].get("unit", model["time"]["unit"])
    if unit != model["time"]["unit"]:
        error(p, ptr("time_domain", "unit"),
              f"time unit {unit!r} differs from model time unit {model['time']['unit']!r}")


def check_target(p, d, docs, project):
    variables = {}
    for i, v in enumerate(d["variables"]):
        if v["id"] in variables:
            error(p, ptr("variables", i, "id"), f"duplicate variable id {v['id']!r}")
            continue
        variables[v["id"]] = v
        if "lower_bound" in v and "upper_bound" in v and v["lower_bound"] > v["upper_bound"]:
            error(p, ptr("variables", i), f"lower_bound {v['lower_bound']} is above upper_bound {v['upper_bound']}")
    data = check_file(p, ("data",), d["data"])
    if not data:
        return
    c, dialect = d["columns"], d.get("dialect", {})
    delimiter, quotechar = dialect.get("delimiter", ","), dialect.get("quotechar", '"')
    # Python's csv module silently misreads an equal delimiter and quotechar, so such a file is not read at all.
    # (The schema already refuses a line break as either.)
    if delimiter == quotechar:
        error(p, ptr("dialect"), f"delimiter and quotechar are both {delimiter!r}")
        return
    missing_token = dialect.get("missing_token")
    outside = {}  # variable id -> number of values outside its bounds

    def check_row(i, row):
        var = row[c["variable_id"]]
        unit = row[c["unit"]] if "unit" in c and c["unit"] in row else None
        if var not in variables:
            error(data, i, f"unknown variable_id {var!r}")
        elif unit and unit != missing_token and unit != variables[var]["unit"]:
            error(data, i, f"unit {unit!r} differs from variable unit {variables[var]['unit']!r}")
        if not is_number(row[c["time"]]):
            error(data, i, "time is not numeric")
        # A `missing` cell is exactly `true` or `false` (§7); no other spelling counts as either.
        missing = row[c["missing"]] if "missing" in c and c["missing"] in row else None
        if missing not in (None, "true", "false"):
            error(data, i, f"missing is {missing!r}, not 'true' or 'false'")
        # Bounds (§7) are inclusive limits on the quantity a variable measures, so a recorded value outside them is a
        # warning, not an error. Skipped: missing rows, missing_token and empty cells, and censored rows (what `value`
        # means on a censored row is not defined yet). A variable whose bounds contradict each other (reported above)
        # is not checked.
        value = row[c["value"]]
        censoring = row[c["censoring"]] if "censoring" in c and c["censoring"] in row else None
        if (var not in variables or value == missing_token or not is_number(value) or missing == "true"
                or censoring not in (None, "", "none", missing_token)):
            return
        lower, upper = variables[var].get("lower_bound"), variables[var].get("upper_bound")
        if lower is not None and upper is not None and lower > upper:
            return
        if lower is not None and float(value) < lower:
            kind, bound = "below its lower_bound", lower
        elif upper is not None and float(value) > upper:
            kind, bound = "above its upper_bound", upper
        else:
            return
        outside[var] = outside.get(var, 0) + 1
        warning(data, i, f"value {value} of variable {var!r} is {kind} {bound}", show=outside[var] <= MAX_BOUND_WARNINGS)
    check_csv(data, [c[k] for k in ("series_id", "variable_id", "time", "value")],
              check_row, delimiter, quotechar)
    for var, n in outside.items():
        if n > MAX_BOUND_WARNINGS:
            print(f"WARNING {data}: variable {var!r} has {n} values outside its bounds "
                  f"({n - MAX_BOUND_WARNINGS} more than printed)")


def parameterization_expressions(d):
    """(pointer parts, value) of each expression slot of parameterization `d` (§5.1); values may be numbers."""
    for i, c in enumerate(d.get("constraints", [])):
        yield ("constraints", i), c
    for i, x in enumerate(d.get("derived_quantities", [])):
        yield ("derived_quantities", i, "expression"), x["expression"]
    for i, m in enumerate(d["mappings"]):
        yield ("mappings", i, "expression"), m.get("expression")
        if m["likelihood"]["family"] != "custom":
            for k, v in m["likelihood"]["parameters"].items():
                yield ("mappings", i, "likelihood", "parameters", k), v
    for key in ("parameters", "initial_conditions"):
        for i, x in enumerate(d.get(key, [])):
            yield (key, i, "initial"), x.get("initial")
            prior = x.get("prior", {})
            if prior.get("family") != "custom":
                for k, v in prior.get("parameters", {}).items():
                    yield (key, i, "prior", "parameters", k), v


def check_parameterization(p, d, docs, project):
    for loc, s in parameterization_expressions(d):
        check_expr(p, loc, s)
    model = lookup(docs, p, d, "model_id", "model")
    sim = lookup(docs, p, d, "simulation_id", "simulation")
    target = lookup(docs, p, d, "target_id", "target")
    if sim and sim["model_id"] != d["model_id"]:
        error(p, ptr("simulation_id"),
              f"simulation {d['simulation_id']!r} uses model {sim['model_id']!r}, not {d['model_id']!r}")
    if model:
        sources, states = ids(model["parameters"]) | {OBSERVATION_ERROR}, ids(model["states"])
        for i, x in enumerate(d["parameters"]):
            if x["source"] not in sources:
                error(p, ptr("parameters", i, "source"), f"unknown model parameter {x['source']!r}")
        for i, x in enumerate(d.get("initial_conditions", [])):
            if x["source"] not in states:
                error(p, ptr("initial_conditions", i, "source"), f"unknown model state {x['source']!r}")
    outputs = {x["id"]: x["unit"] for x in model["outputs"]} if model else {}
    # Reversed so that the first of any duplicate ids wins, as in check_target.
    variables = {x["id"]: x["unit"] for x in reversed(target["variables"])} if target else {}
    for i, m in enumerate(d["mappings"]):
        v, q = m["variable_id"], m["model_quantity"]
        if target and v not in variables:
            error(p, ptr("mappings", i, "variable_id"), f"unknown target variable {v!r}")
        if model and q not in outputs and "expression" not in m:
            error(p, ptr("mappings", i, "model_quantity"), f"unknown model output {q!r}")
        if v in variables and q in outputs and not {"expression", "unit_conversion"} & m.keys() and variables[v] != outputs[q]:
            error(p, ptr("mappings", i),
                  f"variable unit {variables[v]!r} differs from model output unit {outputs[q]!r} "
                  f"and no unit_conversion is declared")
    if model and target:
        unit = target.get("time_unit", project.get("default_time_unit"))
        if unit is not None and unit != model["time"]["unit"]:
            error(p, ptr("target_id"),
                  f"target time unit {unit!r} differs from model time unit {model['time']['unit']!r}")


def check_run(p, d, docs, project):
    pz = lookup(docs, p, d, "parameterization_id", "parameterization")
    lookup(docs, p, d, "simulation_id", "simulation")
    if pz and ("simulation", d["simulation_id"]) in docs and d["simulation_id"] != pz["simulation_id"]:
        error(p, ptr("simulation_id"),
              f"parameterization {d['parameterization_id']!r} uses simulation {pz['simulation_id']!r}")


def check_result(p, d, docs, project):
    run = lookup(docs, p, d, "run_id", "run")
    pz = lookup(docs, p, d, "parameterization_id", "parameterization")
    run_pz = run and run["parameterization_id"]
    if pz and ("parameterization", run_pz) in docs and run_pz != d["parameterization_id"]:
        error(p, ptr("parameterization_id"), f"run {d['run_id']!r} used parameterization {run_pz!r}")
    params = parameter_ids(pz) if pz else None
    for i, s in enumerate(d.get("summaries", [])):
        if params is not None and s["parameter_id"] not in params:
            error(p, ptr("summaries", i, "parameter_id"), f"unknown parameterization parameter {s['parameter_id']!r}")
    for i, a in enumerate(d["artifacts"]):
        f = check_file(p, ("artifacts", i), a)
        media_type = a.get("media_type", "text/csv").split(";")[0].strip().lower()
        if f and media_type == "text/csv" and a.get("role") in RESULT_CSVS:
            check_result_csv(f, RESULT_CSVS[a["role"]], d, pz, docs)


def check_result_csv(f, columns, result, pz, docs):
    run_known = ("run", result["run_id"]) in docs
    params = parameter_ids(pz) if pz else None
    model, target = (get(docs, "model", pz["model_id"]), get(docs, "target", pz["target_id"])) if pz else (None, None)
    variables = ids(target["variables"]) | ids(model["states"]) | ids(model["outputs"]) if model and target else None

    def check_row(i, row):
        for c, rule in columns.items():
            v = row[c]
            if rule.endswith("?") and not v:
                continue
            rule = rule.rstrip("?")
            if rule == "run" and run_known and v != result["run_id"]:
                error(f, i, f"run_id {v!r} differs from result run_id {result['run_id']!r}")
            elif rule == "int" and not is_number(v, integral=True):
                error(f, i, f"{c} is not an integer")
            elif rule == "num" and not is_number(v):
                error(f, i, f"{c} is not numeric")
            elif rule == "scale" and v not in ("natural", "transformed"):
                error(f, i, f"scale {v!r} is not 'natural' or 'transformed'")
            elif rule == "param" and params is not None and v not in params:
                error(f, i, f"unknown parameter_id {v!r}")
            elif rule == "var" and variables is not None and v not in variables:
                error(f, i, f"unknown variable_id {v!r}")
    check_csv(f, list(columns), check_row)


CHECKS = {"model": check_model, "simulation": check_simulation, "target": check_target,
          "parameterization": check_parameterization, "run": check_run, "result": check_result}


def finish():
    if error_count:
        print(f"FAILED with {error_count} error(s)")
        return 1
    print("OK: project passed schema and basic reference checks"
          + (f" ({warning_count} warning(s))" if warning_count else ""))
    return 0


def main():
    manifest = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT/'examples/project.json').resolve()
    try:
        project = load(manifest)
    except (OSError, ValueError) as e:
        error(manifest, None, f"cannot load JSON: {e}")
        return finish()
    validate_json(project, "project", manifest)
    if not isinstance(project, dict):
        return finish()
    docs = {}  # (kind, manifest id) -> (path, document, passed schema validation)
    for plural, kind in KINDS:
        entries = project.get(plural)
        for i, r in enumerate(entries if isinstance(entries, list) else []):
            if not isinstance(r, dict) or not isinstance(r.get("id"), str):
                continue  # reported by schema validation
            if (kind, r["id"]) in docs:
                error(manifest, ptr(plural, i, "id"), f"duplicate {kind} id {r['id']!r}")
                continue
            p = check_file(manifest, (plural, i), r) if isinstance(r.get("href"), str) else None
            doc, ok = None, False
            if p:
                try:
                    doc = load(p)
                except (OSError, ValueError) as e:
                    error(p, None, f"cannot load JSON: {e}")
                else:
                    ok = validate_json(doc, kind, p)
            if isinstance(doc, dict) and "id" in doc and doc["id"] != r["id"]:
                error(p, ptr("id"), f"referenced id {r['id']} differs from document id {doc['id']}")
            docs[(kind, r["id"])] = (p, doc, ok)
    for (kind, _), (p, d, ok) in docs.items():
        if ok:
            CHECKS[kind](p, d, docs, project)
    return finish()


if __name__ == '__main__':
    raise SystemExit(main())
