"""Tests of the target checks in tools/validate.py (variable ids, bounds). Run: uv run python -m unittest discover tests"""
import csv, json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_PRINTED = 5  # MAX_BOUND_WARNINGS in tools/validate.py


def validate(edit_target=None, edit_rows=None, csv_format=None):
    """Copy examples/, apply `edit_target(descriptor)` and `edit_rows(rows)`, run the validator.
    The CSV is rewritten with `csv_format` (csv.DictWriter keywords) if given. Return (exit code, output lines)."""
    with tempfile.TemporaryDirectory() as tmp:
        # Resolved, as the validator prints paths: on macOS the temporary directory is behind a symbolic link.
        project = Path(tmp).resolve() / "examples"
        shutil.copytree(ROOT / "examples", project)
        if edit_target:
            path = project / "target.json"
            d = json.loads(path.read_text(encoding="utf-8"))
            edit_target(d)
            path.write_text(json.dumps(d), encoding="utf-8")
        if edit_rows or csv_format:
            path = project / "data" / "observations.csv"
            with path.open(encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                names, rows = reader.fieldnames, list(reader)
            if edit_rows:
                edit_rows(rows)
            with path.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, names, lineterminator="\n", **(csv_format or {}))
                writer.writeheader()
                writer.writerows(rows)
        done = subprocess.run([sys.executable, str(ROOT / "tools/validate.py"), str(project / "project.json")],
                              capture_output=True, text=True, encoding="utf-8")
        return done.returncode, [x.replace(str(project), "<p>").replace("\\", "/") for x in done.stdout.splitlines()]


def levels(out, level):
    """The output lines that start with `level` (ERROR or WARNING)."""
    return [x for x in out if x.startswith(level)]


def variable(d, var_id):
    return next(v for v in d["variables"] if v["id"] == var_id)


class TargetChecks(unittest.TestCase):
    def test_example_passes(self):
        code, out = validate()
        self.assertEqual(code, 0, out)
        self.assertEqual(levels(out, "WARNING"), [])
        self.assertEqual(out[-1], "OK: project passed schema and basic reference checks")

    def test_duplicate_variable_id_first_entry_wins(self):
        # The second entry has another unit and an upper bound the data would exceed: everything, including the
        # parameterization's unit check, uses the first entry, so the duplicate id is the only error.
        code, out = validate(lambda d: d["variables"].append(
            dict(d["variables"][0], name="Again", unit="g", upper_bound=1)))
        self.assertEqual(code, 1)
        self.assertEqual(levels(out, "ERROR"),
                         ["ERROR <p>/target.json:/variables/2/id: duplicate variable id 'plasma_concentration'"])
        self.assertEqual(levels(out, "WARNING"), [])
        self.assertEqual(out[-1], "FAILED with 1 error(s)")

    def test_below_lower_bound_warns(self):
        def edit(rows): rows[0]["value"] = "-0.5"
        code, out = validate(edit_rows=edit)
        self.assertEqual(code, 0, out)  # a warning does not fail validation
        self.assertEqual(levels(out, "WARNING"), ["WARNING <p>/data/observations.csv:2: value -0.5 of variable "
                                                  "'plasma_concentration' is below its lower_bound 0"])
        self.assertEqual(levels(out, "ERROR"), [])
        self.assertEqual(out[-1], "OK: project passed schema and basic reference checks (1 warning(s))")

    def test_above_upper_bound_warns(self):
        def edit_target(d): variable(d, "plasma_concentration")["upper_bound"] = 20
        code, out = validate(edit_target)
        self.assertEqual(code, 0, out)
        self.assertEqual(levels(out, "WARNING"), ["WARNING <p>/data/observations.csv:2: value 21.8 of variable "
                                                  "'plasma_concentration' is above its upper_bound 20"])

    def test_upper_bound_zero_is_a_bound(self):
        def edit_target(d):
            variable(d, "plasma_concentration").pop("lower_bound")
            variable(d, "plasma_concentration")["upper_bound"] = 0
        code, out = validate(edit_target)
        self.assertEqual(code, 0, out)
        self.assertEqual(len(levels(out, "WARNING")), 4, out)
        self.assertEqual(levels(out, "WARNING")[0], "WARNING <p>/data/observations.csv:2: value 21.8 of variable "
                                                    "'plasma_concentration' is above its upper_bound 0")

    def test_bounds_are_inclusive(self):
        def edit_target(d): variable(d, "plasma_concentration").update(lower_bound=15.2, upper_bound=21.8)
        def edit_rows(rows):
            for r in rows:
                if r["variable_id"] == "plasma_concentration" and r["value"] not in ("21.8", "15.2"): r["value"] = "18"
        def edit_outside(rows):
            edit_rows(rows)
            rows[0]["value"], rows[1]["value"] = "21.81", "15.19"  # control: just outside
        self.assertEqual(levels(validate(edit_target, edit_rows)[1], "WARNING"), [])
        self.assertEqual(len(levels(validate(edit_target, edit_outside)[1], "WARNING")), 2)

    def test_missing_cells_are_skipped(self):
        def edit(rows):
            rows[0].update(value="", missing="true")      # empty missing cell
            rows[1].update(value="-99", missing="true")   # flagged missing, sentinel value
            rows[2]["value"] = "-98"                      # control: observed, so it is reported
        code, out = validate(edit_rows=edit)
        self.assertEqual(code, 0, out)
        self.assertEqual([x.split(":")[1] for x in levels(out, "WARNING")], ["4"])

    def test_missing_is_exactly_true_or_false(self):
        # Only the token `true` marks a missing row. Any other spelling is an error, and the row is not treated as
        # missing: its sentinel value is still compared with the bounds.
        for token in ("True", "TRUE", "1", "yes", " true", ""):
            with self.subTest(token=token):
                def edit(rows): rows[0].update(value="-99", missing=token)
                code, out = validate(edit_rows=edit)
                self.assertEqual(code, 1, out)
                self.assertEqual(levels(out, "ERROR"), [f"ERROR <p>/data/observations.csv:2: missing is {token!r}, "
                                                        "not 'true' or 'false'"])
                self.assertEqual([x.split(":")[1] for x in levels(out, "WARNING")], ["2"])

    def test_no_missing_column(self):
        def edit_target(d): del d["columns"]["missing"]
        def edit_rows(rows): rows[0].update(value="-99", missing="1")  # the column is not mapped, so it is not read
        code, out = validate(edit_target, edit_rows)
        self.assertEqual((code, levels(out, "ERROR")), (0, []), out)
        self.assertEqual([x.split(":")[1] for x in levels(out, "WARNING")], ["2"])

    def test_censored_rows_are_skipped(self):
        def edit(rows):
            for r, censoring in zip(rows, ("left", "right", "interval")):
                r.update(value="-5", censoring=censoring)  # a value on a censored row is not compared
            rows[3].update(value="-98", censoring="none")  # control: not censored, so it is reported
            rows[4].update(value="-97", censoring="")      # control: an empty cell is not censored either
        code, out = validate(edit_rows=edit)
        self.assertEqual((code, levels(out, "ERROR")), (0, []), out)
        self.assertEqual([x.split(":")[1] for x in levels(out, "WARNING")], ["5", "6"])

    def test_missing_token_is_skipped(self):
        def edit_target(d): d["dialect"]["missing_token"] = "-99"  # numeric: would be below the lower bound
        def edit_rows(rows):
            rows[0].update(value="-99", unit="-99")
            rows[1]["value"] = "-98"                      # control
        code, out = validate(edit_target, edit_rows)
        self.assertEqual(code, 0, out)
        self.assertEqual([x.split(":")[1] for x in levels(out, "WARNING")], ["3"])

    def test_no_bounds_given(self):
        def edit_target(d):
            for v in d["variables"]: v.pop("lower_bound", None)
        def edit_rows(rows): rows[0]["value"] = "-1000"
        code, out = validate(edit_target, edit_rows)
        self.assertEqual(code, 0, out)
        self.assertEqual(levels(out, "WARNING"), [])
        self.assertEqual(levels(out, "ERROR"), [])

    def test_warnings_are_capped_per_variable(self):
        extra = 8
        def edit_rows(rows):
            for r in rows:
                if r["variable_id"] == "peripheral_amount": r["value"] = "-1"
            template = next(r for r in rows if r["variable_id"] == "peripheral_amount")
            rows.extend(dict(template, observation_id=f"x{i}") for i in range(extra))
        total = 3 + extra  # three observed peripheral_amount rows in the example (the fourth is missing)
        code, out = validate(edit_rows=edit_rows)
        self.assertEqual(code, 0, out)
        warnings = levels(out, "WARNING")
        self.assertEqual(len(warnings), MAX_PRINTED + 1, out)
        self.assertIn(f"variable 'peripheral_amount' has {total} values outside its bounds "
                      f"({total - MAX_PRINTED} more than printed)", warnings[-1])
        self.assertEqual(out[-1], f"OK: project passed schema and basic reference checks ({total} warning(s))")

    def test_lower_bound_above_upper_bound(self):
        def edit_target(d): variable(d, "plasma_concentration").update(lower_bound=5, upper_bound=1)
        code, out = validate(edit_target)
        self.assertEqual(code, 1)
        self.assertEqual(levels(out, "ERROR"), ["ERROR <p>/target.json:/variables/0: lower_bound 5 is above "
                                                "upper_bound 1"])
        self.assertEqual(levels(out, "WARNING"), [])  # contradictory bounds are not applied to the data


class Dialect(unittest.TestCase):
    """The descriptor's dialect is honoured when the validator reads the CSV."""

    @staticmethod
    def with_dialect(**dialect):
        def edit(d): d["dialect"].update(dialect)
        return edit

    @staticmethod
    def quoted_series(rows):
        rows[0]["series_id"] = "S,1;x"  # contains both common delimiters, so the writer quotes it

    def test_other_quotechar(self):
        code, out = validate(self.with_dialect(quotechar="'"), self.quoted_series, dict(quotechar="'"))
        self.assertEqual((code, levels(out, "ERROR")), (0, []), out)

    def test_other_quotechar_with_other_delimiter(self):
        code, out = validate(self.with_dialect(quotechar="'", delimiter=";"), self.quoted_series,
                             dict(quotechar="'", delimiter=";"))
        self.assertEqual((code, levels(out, "ERROR")), (0, []), out)

    def test_double_quote_is_an_ordinary_character_under_another_quotechar(self):
        def edit_rows(rows):
            rows[0]["group_id"] = '"control'  # would open a quoted field under the default quotechar
            rows[2]["value"] = "-98"          # a later row that must still be read (and warned about)
        code, out = validate(self.with_dialect(quotechar="'"), edit_rows,
                             dict(quotechar="'", quoting=csv.QUOTE_NONE, escapechar="\\"))
        self.assertEqual((code, levels(out, "ERROR")), (0, []), out)
        self.assertEqual([x.split(":")[1] for x in levels(out, "WARNING")], ["4"])

    def test_default_quotechar_is_double_quote(self):
        def edit_target(d): del d["dialect"]["quotechar"]
        code, out = validate(edit_target, self.quoted_series)
        self.assertEqual((code, levels(out, "ERROR")), (0, []), out)

    def test_wrong_quotechar_is_detected(self):
        # Written with ' but declared as ": the quoted series id is split into extra fields and the row is misread.
        code, out = validate(self.with_dialect(quotechar='"'), self.quoted_series, dict(quotechar="'"))
        self.assertEqual(code, 1, out)
        self.assertTrue(any(x.startswith("ERROR <p>/data/observations.csv:2: ") for x in levels(out, "ERROR")), out)

    def test_delimiter_equal_to_quotechar(self):
        code, out = validate(self.with_dialect(quotechar=";", delimiter=";"))
        self.assertEqual(code, 1)
        self.assertEqual(levels(out, "ERROR"), ["ERROR <p>/target.json:/dialect: delimiter and quotechar are both ';'"])

    def test_line_break_as_delimiter_or_quotechar(self):
        for name in ("delimiter", "quotechar"):
            for char, shown in (("\n", "\\n"), ("\r", "\\r")):
                with self.subTest(name=name, char=shown):
                    code, out = validate(self.with_dialect(**{name: char}))
                    self.assertEqual(code, 1)
                    # Refused by the schema, so there is one error, at the member, and the CSV is not read.
                    errors = levels(out, "ERROR")
                    self.assertEqual(len(errors), 1, out)
                    self.assertTrue(errors[0].startswith(f"ERROR <p>/target.json:/dialect/{name}: "), out)


if __name__ == "__main__":
    unittest.main()
