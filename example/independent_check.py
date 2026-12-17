import argparse
import hashlib
import json
from pathlib import Path
import duckdb
def check(x, y, where):
    if x != y:
        raise RuntimeError(f"{where} — SQL found {x!r}, reported {y!r}")
def inspect(folder, report):
    files = json.loads((Path(__file__).with_name("sources.json")).read_bytes())
    for name, m in files.items():
        check(hashlib.sha256((folder / name).read_bytes()).hexdigest(), m["sha256"], name)
    q = duckdb.connect(":memory:")
    for alias, source in (("early", "73713573"), ("late", "527feea0")):
        q.execute(
            f"create table {alias} as select question_id id, question txt, options opts, answer k, answer_index idx from read_parquet(?)",
            [str(folder / ("mmlupro_" + source + ".parquet"))],
        )
        check(q.execute(f"select count(*),count(distinct id) from {alias}").fetchone(), (12032, 12032), alias)
    q.execute("""create table joined as select a.id,a.txt,a.opts,a.k k1,b.k k2,a.txt=b.txt and a.opts=b.opts ok,
        trim(a.txt)=trim(b.txt) and a.opts<>b.opts and list_sort(a.opts)=list_sort(b.opts) and len(list_distinct(a.opts))=len(a.opts) and a.opts[ascii(a.k)-64]=b.opts[ascii(b.k)-64] moved
        from early a join late b on a.id=b.id""")
    totals = q.execute(
        "select count(*),sum(ok::int),sum((k1<>k2)::int),sum((ok and k1<>k2)::int),sum((moved and k1<>k2)::int) from joined"
    ).fetchone()
    check(
        totals,
        tuple(
            report["release"][k]
            for k in ("shared_ids", "exact_inputs", "letter_changes", "key_changes", "same_answer_moved")
        ),
        "release counts",
    )
    check(
        q.execute("select id,k1,k2 from joined where ok and k1<>k2 order by id").fetchall(),
        [(v["id"], v["old"], v["new"]) for v in report["release"]["changes"] if v["kind"] == "rekeyed"],
        "rekeyed item IDs",
    )
    q.execute("create table predictions(model varchar,id bigint,txt varchar,opts varchar[],k varchar,p varchar)")
    for name in sorted(files):
        if name.endswith(".pred"):
            q.execute(
                """insert into predictions select ?,question_id,question,options,answer,pred from read_json(?,format='array',
                columns={question_id:'BIGINT',question:'VARCHAR',options:'VARCHAR[]',answer:'VARCHAR',pred:'VARCHAR'})""",
                [name.rsplit("_", 1)[0], str(folder / name)],
            )
    n, unique = q.execute("select count(*),count(distinct (model,id)) from predictions").fetchone()
    check(n, unique, "unique run IDs")
    q.execute(
        "create table groups_by_input as select id,txt,opts,count(*) n,count(distinct k) nk from predictions group by id,txt,opts"
    )
    check(
        q.execute("select count(*) from groups_by_input where n=10").fetchone()[0],
        report["archive"]["shared_inputs"],
        "archive overlap",
    )
    check(
        q.execute(
            "select id,model,k,p from predictions join groups_by_input using(id,txt,opts) where nk>1 order by id,model"
        ).fetchall(),
        sorted(
            (r["id"], e["run"], e["key"], e["prediction"]) for r in report["archive"]["conflicts"] for e in r["records"]
        ),
        "archive disagreements",
    )
    q.execute("""create table joined_scores as select model,id,k1,k2,case when regexp_full_match(p,'[A-Z]') and ascii(p)-64<=len(opts) then p end pred
        from predictions join joined using(id,txt,opts) where ok""")
    drop = "where pred is not null" if report["missing"] == "drop" else ""
    q.execute(
        f"create table grades as select model,id,(k1<>k2)::int diff,coalesce((pred=k1)::int,0) x,coalesce((pred=k2)::int,0) y from joined_scores {drop}"
    )
    sql = """select a.model,b.model,count(*),sum(a.diff),sum(a.x),sum(a.y),sum(b.x),sum(b.y),sum((a.y>a.x)::int),sum((a.y<a.x)::int),sum((b.y>b.x)::int),sum((b.y<b.x)::int)
        from grades a join grades b on a.id=b.id and a.model<b.model group by a.model,b.model order by a.model,b.model"""
    pairs = q.execute(sql).fetchall()
    given = []
    for r in report["scoring"]["pairs"]:
        a, b = r["scores"]
        given.append(
            (
                a["name"],
                b["name"],
                r["n"],
                r["changed_keys"],
                a["before"],
                a["after"],
                b["before"],
                b["after"],
                a["gains"],
                a["losses"],
                b["gains"],
                b["losses"],
            )
        )
    check(len(pairs), 45, "number of pairs")
    check(pairs, sorted(given), "paired counts")
    check(
        q.execute("select model,count(*),sum(x),sum(y) from grades group by model order by model").fetchall(),
        sorted((r["name"], r["n"], r["before"], r["after"]) for r in report["scoring"]["singles"]),
        "individual trajectories",
    )
    rev = sum((r[4] - r[6]) * (r[5] - r[7]) < 0 for r in pairs)
    check(rev, report["scoring"]["outcomes"].get("reversal", 0), "reversals")
    print(
        f"SQL matched {n:,} archived rows, {len(pairs)} paired comparisons and {totals[3]} changed keys. Policy = {report['missing']}."
    )
if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("report", type=Path)
    p.add_argument("--cache", type=Path, default=Path(__file__).parent / "cache")
    a = p.parse_args()
    inspect(a.cache, json.loads(a.report.read_bytes()))
