from pathlib import Path
import tempfile
from decimal import Decimal

import duckdb
from dbt.cli.main import dbtRunner

project = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as scratch:
    database = Path(scratch) / 'lab.duckdb'
    with duckdb.connect(str(database)) as db:
        db.execute("""
            create table raw_sales (
                sales_line_id varchar, business_date date, gross decimal(10,2), change_seq integer
            );
            create table raw_returns (
                return_id varchar, sales_line_id varchar, amount decimal(10,2), change_seq integer
            );
            insert into raw_sales values ('OLD','2026-09-21',100,1), ('RECENT','2026-11-01',60,1);
            insert into raw_returns values ('R1','OLD',5,1);
        """)
    # Use a temporary profile so builds cannot overwrite an existing student database.
    (Path(scratch) / 'profiles.yml').write_text(
        'sales_changed_keys:\n  target: local\n  outputs:\n    local:\n'
        f'      type: duckdb\n      path: "{database.as_posix()}"\n      threads: 1\n'
    )

    def build(lower, upper, expected):
        result = dbtRunner().invoke([
            'run', '--project-dir', str(project), '--profiles-dir', scratch,
            '--target-path', str(Path(scratch) / 'target'),
            '--log-path', str(Path(scratch) / 'logs'),
            '--vars', f'{{lower_seq: {lower}, upper_seq: {upper}}}',
        ])
        if not result.success:
            raise RuntimeError(result.exception or 'dbt run failed')
        with duckdb.connect(str(database)) as db:
            rows = db.execute("select sales_line_id, net from sales_net order by sales_line_id").fetchall()
        assert rows == [('OLD', Decimal(expected)), ('RECENT', Decimal('60'))], rows
        print(f'Window ({lower}, {upper}]: OLD = {expected} EUR, RECENT = 60 EUR')

    build(0, 1, '95')
    with duckdb.connect(str(database)) as db:
        db.execute("insert into raw_returns values ('R1','OLD',20,2)")
    build(1, 2, '80')
    build(1, 2, '80')
