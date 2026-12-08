"""codecheck: finds each kind of mistake with valid alternatives, and finds nothing in the reference scripts."""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(HERE), str(HERE / "llm")]
import codecheck as cc  # noqa: E402

BAD = '''import coredata as cd
t = cd.table(("Andhra Pradesh", "Krishna"))
t2 = cd.table("Pune")
t2 = t2.with_column(pl.col("rainfall").alias("r"))
x = t2.select(pl.col("hydro.precipitation").mean(), pl.col("canal_present"), pl.col("r"))
y = cd.mws_table()
print(cd.corr(t2, "ci_mean"))
c = t2.select(pl.col("groundwater.over_extraction__holds"))
'''
iss = cc.static_check(BAD)
by = {(i.kind, i.name): i for i in iss}
assert ("place", "('Andhra Pradesh', 'Krishna')") in by
assert "with_columns" in by[("method", "with_column")].suggestions
assert ("undefined", "pl") in by
assert any("ctx_rainfall" in s for s in by[("column", "rainfall")].suggestions)
assert by[("grain", "hydro.precipitation")].category == "grain"
assert any("value of `ctx_canal`" in s for s in by[("column", "canal_present")].suggestions)
assert ("column", "r") not in by                                   # created by alias
assert by[("module_attr", "mws_table")].category == "place/API"
assert any(i.kind == "call" and i.name == "cd.corr" for i in iss)  # argument binding
assert any(i.kind == "call" and "conditions=True" in i.message for i in iss)
assert set(cc.categories(iss)) == set(cc.CATEGORIES)

for p in sorted(HERE.glob("*/kg_guided.py")) + sorted(HERE.glob("*/reference.py")):  # no false alarms on the references
    found = cc.static_check(p.read_text())
    assert not found, (p.parent.name, [i.message for i in found])

r = cc.check("import coredata as cd\nt = cd.table('Pune')\nprint(t.select('rainfall'))\n", name="t_cc.py", timeout=120)
run = [i for i in r["issues"] if i.stage == "run"]
assert r["run"]["exit"] != 0 and run and any("ctx_rainfall" in s for s in run[0].suggestions + [run[0].message]), run
print(f"ok: {len(iss)} issues on the bad script; references clean; dry run reports the column with alternatives")

empty = cc.result_issues("shape: (0, 14)\n")
assert empty and empty[0].category == "result"
print("ok: an empty printed table is reported")

lit = cc.static_check("import coredata as cd\nimport polars as pl\nt = cd.table('Pune')\n"
                      "t = t.with_columns(pl.when(pl.col('f_hill') > 0).then('steep').otherwise('flat').alias('k'))\n")
assert any("pl.lit('steep')" in s for i in lit for s in i.suggestions), lit
print("ok: a string in then()/otherwise() is flagged as a column name")

old = cc.static_check("import coredata as cd\nimport polars as pl\nt = cd.table('Pune')\ng = t.groupby('tehsil').agg(pl.col('ci_mean').apply(lambda v: v))\n")
assert any("group_by" in x for i in old for x in i.suggestions) and any("map_elements" in x for i in old for x in i.suggestions), old
print("ok: pre-1.0 Polars names get their new names")

fixed, notes = cc.autofix("import coredata as cd\nimport polars as pl\nt = cd.table('Pune')\n"
                          "g = t.groupby('tehsil').agg(pl.col('ci_mean').cumsum().alias('c'))\n"
                          "t = t.with_columns(pl.when(pl.col('f_hill') > 0).then('steep').otherwise('flat').alias('k'))\n"
                          "y = cd.table('Godda')\nprint(y.filter(pl.col('year') == 2020).select('hydro.precipitation'))\n")
assert ".group_by(" in fixed and ".cum_sum(" in fixed and "pl.lit('steep')" in fixed and "cd.table('Godda', grain='year')" in fixed, fixed
assert "cd.table('Pune')" in fixed                     # a table whose columns are all on its grain is left alone
assert not cc.static_check(fixed), [i.message for i in cc.static_check(fixed)]
print(f"ok: autofix made {len(notes)} fixes and the result checks clean")

fx, notes = cc.autofix("import coredata as cd\nimport polars as pl\nt = cd.table('Pune')\ncd.need(t, 'year', 'hydro.delta_g')\n"
                       "s = t.select('tehsil').unique().to_list()\nv = t['ci_mean'].shift_and_fill(-1, fill_value=0)\n")
assert "cd.table('Pune', grain='year')" in fx and ".to_series().to_list()" in fx and ".shift(-1" in fx, (fx, notes)
print("ok: autofix follows a table passed to cd.need, Series renames, DataFrame.to_list")

flat = cc.static_check("import coredata as cd\nimport polars as pl\nt = cd.table('Pune', grain='season')\n"
                       "a = t.group_by('season').agg(pl.col('dg_share').mean())\n"
                       "b = t.group_by('season').agg(pl.col('hseas.delta_g').mean())\n"
                       "y = cd.table('Pune', grain='year').filter(pl.col('year') == 2022)\nc = y.select(['dg_mean']).mean()\n")
fl = [(i.line, i.name) for i in flat if i.kind == "constant"]
assert (4, "dg_share") in fl and (7, "dg_mean") in fl and not any(l == 5 for l, _ in fl), fl
assert any("hseas.delta_g" in s for i in flat if i.name == "dg_share" for s in i.suggestions)
print("ok: per-year or per-season results from columns that do not vary there are flagged, with the columns that do")

iss = cc.runtime_issue({"exit": 1, "stderr": 'polars.exceptions.ColumnNotFoundError: unable to find column "dg_mean_mean"; valid columns: []'})
assert "dg_mean" in iss.suggestions[0] and "aggregate" in iss.suggestions[0], iss.suggestions
iss = cc.runtime_issue({"exit": 1, "stderr": "TypeError: cannot create expression literal for value of type DataFrame."})
assert any(".item()" in s for s in iss.suggestions)
assert any("mws_id" in s for s in cc.coredata.suggest("entity", "year"))
print("ok: hints for derived names, DataFrames inside expressions, and id-like names")

fx, notes = cc.autofix("import coredata as cd\nimport polars as pl\ndf = cd.table('Pune')\ncd.need(df, 'mws_id', 'mean_x')\n"
                       "a = df.group_by('tehsil').agg(pl.col('dg_mean').mean().alias('mean_x'), pl.count().alias('n'))\n"
                       "c = cd.table('Pune')\nprint(c.filter(pl.col('groundwater.over_extraction__holds')).height)\n")
assert "cd.need(df, 'mws_id')" in fx and "pl.len()" in fx and "cd.table('Pune', conditions=True)" in fx, fx
iss = cc.runtime_issue({"exit": 1, "stderr": 'polars.exceptions.ColumnNotFoundError: unable to find column "dg_trend"; valid columns: ["mws_id", "m"]'})
assert iss.category == "column" and "holds only" in iss.suggestions[0] and not any("grain=" in s for s in iss.suggestions)
print("ok: autofix: created names out of cd.need, pl.count() -> pl.len(), conditions=True; derived-frame hint")
