import duckdb

db = duckdb.connect()
db.execute("""
create table delivery_ledger (
    delivery_id varchar primary key,
    state varchar not null check (state in ('STAGED','CLAIMED','SUBMITTED','LOADED')),
    attempt_id varchar,
    query_id varchar
);
create table staged_sales (
    source_system varchar, order_id varchar, line_no integer, delivery_id varchar,
    primary key (delivery_id, source_system, order_id, line_no)
);
create table raw_sales (
    source_system varchar, order_id varchar, line_no integer, delivery_id varchar,
    primary key (source_system, order_id, line_no)
);
insert into delivery_ledger values ('D001','STAGED',null,null), ('D002','STAGED',null,null);
insert into staged_sales values
    ('VENDOR_A','O100',1,'D001'), ('VENDOR_A','O101',1,'D001'),
    ('VENDOR_A','O102',1,'D001'), ('VENDOR_A','O103',1,'D002');
create table unsafe_sales as select * from staged_sales where delivery_id='D001';
""")
merge = """
merge into raw_sales as target
using (select * from staged_sales where delivery_id = ?) as incoming
on target.source_system = incoming.source_system
and target.order_id = incoming.order_id
and target.line_no = incoming.line_no
when not matched then insert (source_system, order_id, line_no, delivery_id)
values (incoming.source_system, incoming.order_id, incoming.line_no, incoming.delivery_id)
"""

def submit(delivery, attempt, simulated_query_id):
    claimed = db.execute("""
        update delivery_ledger set state='CLAIMED', attempt_id=?
        where delivery_id=? and state='STAGED' returning delivery_id
    """, [attempt, delivery]).fetchall()
    assert claimed == [(delivery,)]
    # Model the durable intent record before submitting the warehouse write.
    db.execute("""
        update delivery_ledger set state='SUBMITTED' where delivery_id=? and attempt_id=?
    """, [delivery, attempt])
    # This fixture uses a simulated query ID. DuckDB does not call Snowflake.
    db.execute("""
        update delivery_ledger set query_id=? where delivery_id=? and attempt_id=?
    """, [simulated_query_id, delivery, attempt])
    db.execute(merge, [delivery])

def reconcile(delivery, attempt):
    # Compare the expected keys AND their recorded delivery provenance.
    missing = db.execute("""
        select source_system, order_id, line_no, delivery_id from staged_sales where delivery_id=?
        except
        select source_system, order_id, line_no, delivery_id from raw_sales
    """, [delivery]).fetchall()
    assert not missing
    updated = db.execute("""
        update delivery_ledger set state='LOADED'
        where delivery_id=? and attempt_id=? and state='SUBMITTED' returning state
    """, [delivery, attempt]).fetchall()
    assert updated == [('LOADED',)]

def count_raw():
    return db.execute("select count(*) from raw_sales").fetchone()[0]

submit('D001', 'A1', 'simulated-001')
reconcile('D001', 'A1')
assert count_raw() == 3
submit('D002', 'A2', 'simulated-002')
# Simulated timeout: MERGE committed and the ledger completion write is skipped.
assert db.execute("select state from delivery_ledger where delivery_id='D002'").fetchone() == ('SUBMITTED',)
assert count_raw() == 4
print('After timeout: D002 SUBMITTED, 4 rows in RAW')
claim_retry = db.execute("""
    update delivery_ledger set state='CLAIMED', attempt_id='A3'
    where delivery_id='D002' and state='STAGED' returning delivery_id
""").fetchall()
assert claim_retry == []
assert db.execute("select state from delivery_ledger where delivery_id='D002'").fetchone() == ('SUBMITTED',)
reconcile('D002', 'A2')
assert db.execute("select state from delivery_ledger where delivery_id='D002'").fetchone() == ('LOADED',)
db.execute(merge, ['D002'])
assert count_raw() == 4
print('After reconciliation and a deliberate MERGE replay: D002 LOADED, 4 rows in RAW')
db.execute("""
    begin transaction;
    delete from unsafe_sales;
    insert into unsafe_sales select * from staged_sales where delivery_id='D002';
    commit;
""")
assert db.execute("select count(*) from unsafe_sales").fetchone() == (1,)
print('Unsafe replacement with the supplement alone: 1 row')
