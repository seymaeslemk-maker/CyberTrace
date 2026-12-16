"""Run only inside the isolated ct21a-postgres network, against the restored bench database."""
import csv
import json
import statistics as st
from pathlib import Path

import psycopg2

out = Path(__file__).parent
queries = [s.strip() for s in (out / "queries.sql").read_text().split(";") if s.strip()]
conn = psycopg2.connect(host="ct21a-postgres", dbname="bench", user="postgres")
cur = conn.cursor()
cur.execute("SHOW server_version")
schema = {"version": cur.fetchone()[0]}
for name, query in {
    "columns": """SELECT table_name,column_name,data_type,character_maximum_length,is_nullable
                  FROM information_schema.columns WHERE table_schema='public' ORDER BY table_name,ordinal_position""",
    "constraints": """SELECT conrelid::regclass::text,contype,pg_get_constraintdef(oid)
                      FROM pg_constraint WHERE connamespace='public'::regnamespace ORDER BY 1,2,3""",
    "indexes": "SELECT indexname,indexdef FROM pg_indexes WHERE schemaname='public' ORDER BY indexname",
}.items():
    cur.execute(query)
    schema[name] = cur.fetchall()
assert len(schema["indexes"]) == 16
(out / "schema.json").write_text(json.dumps(schema, indent=2))
tables = ("network_logs", "model_runs", "threat_events")
cur.execute("CREATE SCHEMA experiment")
cur.execute("SET LOCAL search_path = experiment, public")
for table in tables:
    cur.execute(f"CREATE TABLE experiment.{table} AS TABLE public.{table}")
records, plans = [], {}
for size in ("base", "scale"):
    if size == "scale":
        # Duplicate only the measurement copy. Give each row its own ID.
        for table, copies in (("network_logs", 10), ("threat_events", 10000)):
            columns = [c[1] for c in schema["columns"] if c[0] == table]
            fields = {c: "src."+c for c in columns}
            fields["id"] = "row_number() OVER (ORDER BY g,src.id)"
            if table == "threat_events":
                fields.update(model_run_id="1", source_log_id="((g-1)*3+src.id-1)%50000+1",
                              risk_level="CASE WHEN g%100=0 THEN 'critical' ELSE 'low' END")
            cur.execute(f"TRUNCATE experiment.{table}")
            cur.execute(f"""INSERT INTO experiment.{table} SELECT {','.join(fields.values())}
                            FROM public.{table} src CROSS JOIN generate_series(1,{copies}) g""")
    for table in tables:
        cur.execute(f"ANALYZE experiment.{table}")
    cur.execute("SELECT (SELECT count(*) FROM network_logs),(SELECT count(*) FROM threat_events),(SELECT count(*) FROM model_runs)")
    print(size, cur.fetchone(), flush=True)
    for block, indexed in enumerate((False, True, True, False)):
        cur.execute("SAVEPOINT block")
        if indexed:
            for _, ddl in schema["indexes"]:
                cur.execute(ddl.replace(" ON public.", " ON experiment."))
        cur.execute("SELECT count(*) FROM pg_indexes WHERE schemaname='experiment'")
        assert cur.fetchone()[0] == (16 if indexed else 0)
        mode = "indexed" if indexed else "plain"
        for step in range(12):
            for i, sql in enumerate(queries, 1):
                cur.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) "+sql)
                plan = cur.fetchone()[0][0]
                if step < 2:
                    continue
                key = f"{size}-{mode}-Q{i}"
                plans.setdefault(key, []).append(plan)
                root = plan["Plan"]
                records.append([key,block,step-1,plan["Planning Time"],plan["Execution Time"],
                                root["Actual Rows"],root["Shared Hit Blocks"],root["Shared Read Blocks"]])
        cur.execute("ROLLBACK TO SAVEPOINT block")
        cur.execute("RELEASE SAVEPOINT block")
conn.rollback()
conn.close()
(out / "plans.json").write_text(json.dumps(plans, separators=(",",":")))
with (out / "runs.csv").open("w",newline="") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow("key block repeat planning_ms execution_ms rows hit read".split())
    writer.writerows(records)


def scans(node):
    if "Scan" in node["Node Type"]:
        yield node["Node Type"] + " " + node.get("Index Name", node.get("Relation Name", ""))
    for child in node.get("Plans", []):
        yield from scans(child)


with (out / "summary.csv").open("w",newline="") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow("key rows plan_median plan_mean exec_median exec_mean scans".split())
    for key, samples in plans.items():
        assert len(samples) == 20
        values = [round(fn([p[item] for p in samples]), 6)
                  for item in ("Planning Time", "Execution Time") for fn in (st.median, st.mean)]
        kinds = sorted({s for p in samples for s in scans(p["Plan"])})
        writer.writerow([key,samples[0]["Plan"]["Actual Rows"],*values," / ".join(kinds)])
