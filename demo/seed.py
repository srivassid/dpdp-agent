"""Create a synthetic school database. Usage: python demo/seed.py <admin database URL>"""
import sys
from datetime import date, datetime

from sqlalchemy import Boolean, Column, Date, DateTime, Integer, MetaData, String, Table, create_engine, insert

meta = MetaData()
students = Table(
    "students", meta,
    Column("id", Integer, primary_key=True),
    Column("admission_no", String(20), nullable=False),
    Column("student_name", String(100)),
    Column("dob", Date),
    Column("parent_phone", String(20)),
    Column("aadhaar_no", String(20)),
    Column("photo_consent", Boolean),
    Column("created_at", DateTime),
)
staff = Table(
    "staff", meta,
    Column("id", Integer, primary_key=True),
    Column("staff_name", String(100)),
    Column("email", String(100)),
    Column("salary", Integer),
)


def seed(url: str) -> None:
    engine = create_engine(url)
    meta.drop_all(engine)
    meta.create_all(engine)
    y = date.today().year
    rows = [  # admission_no, name, dob, flag, created
        ("A001", "Test Child One", date(y - 10, 1, 5), True, datetime(y - 1, 4, 1)),
        ("A002", "Test Child Two", date(y - 12, 6, 9), False, datetime(y - 1, 4, 1)),
        ("A003", "Test Adult", date(y - 22, 3, 3), None, datetime(y - 9, 4, 1)),
        ("A004", "Test No Birthdate", None, None, datetime(y - 1, 4, 1)),
    ]
    with engine.begin() as conn:
        conn.execute(insert(students), [
            {"admission_no": a, "student_name": n, "dob": d, "parent_phone": "0000000000",
             "aadhaar_no": None, "photo_consent": f, "created_at": c} for a, n, d, f, c in rows])
        conn.execute(insert(staff), [{"staff_name": "Test Teacher", "email": "t@example.invalid", "salary": 1}])
    engine.dispose()


if __name__ == "__main__":
    seed(sys.argv[1])
    print("seeded")
