from decimal import Decimal
import duckdb

db = duckdb.connect()
db.execute("""
create table sales (sale_id varchar, business_date date, currency varchar, amount decimal(10,2));
insert into sales values ('DE1','2026-09-30','EUR',100), ('UK1','2026-09-30','GBP',100);
create table rates (
    rate_set varchar, rate_date date, currency varchar, eur_per_unit decimal(8,4),
    primary key (rate_set, rate_date, currency)
);
insert into rates values
    ('APPROVED','2026-09-30','EUR',1), ('APPROVED','2026-09-30','GBP',1.16),
    ('REVISED','2026-09-30','EUR',1), ('REVISED','2026-09-30','GBP',1.18);
""")
join = """
select s.sale_id, s.amount * r.eur_per_unit as report_amount
from sales s left join rates r
on s.business_date = r.rate_date and s.currency = r.currency
"""
unsafe = db.execute(join).fetchall()
assert len(unsafe) == 4
print('Two complete rate sets without a single-set filter: 4 rows')

def report(rate_set):
    rows = db.execute(join + ' and r.rate_set = ? order by s.sale_id', [rate_set]).fetchall()
    missing = [sale_id for sale_id, value in rows if value is None]
    return rows, missing

approved, missing = report('APPROVED')
assert not missing and len(approved) == 2
assert sum(value for _, value in approved) == Decimal('216')
print('APPROVED: 2 rows, 216 EUR; UK1 = 116 EUR')
revised, missing = report('REVISED')
assert not missing and len(revised) == 2
assert dict(revised)['UK1'] - dict(approved)['UK1'] == Decimal('2')
assert sum(value for _, value in revised) == Decimal('218')
print('REVISED: 2 rows, 218 EUR; UK1 = 118 EUR')
db.execute("insert into rates values ('INCOMPLETE','2026-09-30','EUR',1)")
_, missing = report('INCOMPLETE')
assert missing == ['UK1']
print('INCOMPLETE: publication held; missing rate for UK1')
