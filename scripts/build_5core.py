import duckdb
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT = BASE_DIR / "data" / "raw" / "Cell_Phones_and_Accessories.csv"
OUTPUT = BASE_DIR / "data" / "processed" / "Cell_Phones_5core.csv"

print(f"Input : {INPUT}")
print(f"Output: {OUTPUT}")

if not INPUT.exists():
    raise FileNotFoundError(f"Không tìm thấy file: {INPUT}")

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

con = duckdb.connect()

print("\n[1/4] Đọc dataset gốc...")

con.execute(
    """
    CREATE OR REPLACE TABLE ratings AS
    SELECT *
    FROM read_csv(
        ?,
        header = false,
        columns = {
            'item_id': 'VARCHAR',
            'user_id': 'VARCHAR',
            'rating': 'DOUBLE',
            'timestamp': 'BIGINT'
        }
    )
    """,
    [str(INPUT)]
)

total = con.execute(
    "SELECT COUNT(*) FROM ratings"
).fetchone()[0]

print(f"Dataset gốc: {total:,} ratings")

previous_count = -1
iteration = 0

print("\n[2/4] Thực hiện iterative 5-core...")

while True:
    iteration += 1

    stats = con.execute(
        """
        SELECT
            COUNT(*) AS ratings,
            COUNT(DISTINCT user_id) AS users,
            COUNT(DISTINCT item_id) AS items,
            MIN(user_cnt) AS min_user,
            MIN(item_cnt) AS min_item
        FROM (
            SELECT
                r.*,
                COUNT(*) OVER (
                    PARTITION BY user_id
                ) AS user_cnt,
                COUNT(*) OVER (
                    PARTITION BY item_id
                ) AS item_cnt
            FROM ratings r
        ) x
        """
    ).fetchone()

    ratings, users, items, min_user, min_item = stats

    print(
        f"Vòng {iteration}: "
        f"{ratings:,} ratings | "
        f"{users:,} users | "
        f"{items:,} items | "
        f"min user={min_user} | "
        f"min item={min_item}"
    )

    if ratings == previous_count:
        break

    previous_count = ratings

    con.execute(
        """
        CREATE OR REPLACE TABLE filtered AS
        SELECT
            item_id,
            user_id,
            rating,
            timestamp
        FROM (
            SELECT
                r.*,
                COUNT(*) OVER (
                    PARTITION BY user_id
                ) AS user_cnt,
                COUNT(*) OVER (
                    PARTITION BY item_id
                ) AS item_cnt
            FROM ratings r
        ) x
        WHERE user_cnt >= 5
          AND item_cnt >= 5
        """
    )

    con.execute("DROP TABLE ratings")
    con.execute("ALTER TABLE filtered RENAME TO ratings")

print("\n[3/4] Kiểm tra tập cuối...")

final_stats = con.execute(
    """
    SELECT
        COUNT(*) AS ratings,
        COUNT(DISTINCT user_id) AS users,
        COUNT(DISTINCT item_id) AS items
    FROM ratings
    """
).fetchone()

final_ratings, final_users, final_items = final_stats

min_user, min_item = con.execute(
    """
    SELECT
        MIN(user_cnt),
        MIN(item_cnt)
    FROM (
        SELECT
            user_id,
            item_id,
            COUNT(*) OVER (
                PARTITION BY user_id
            ) AS user_cnt,
            COUNT(*) OVER (
                PARTITION BY item_id
            ) AS item_cnt
        FROM ratings
    ) x
    """
).fetchone()

print("\n========== KẾT QUẢ ==========")
print(f"Ratings : {final_ratings:,}")
print(f"Users   : {final_users:,}")
print(f"Items   : {final_items:,}")
print(f"Min user ratings: {min_user}")
print(f"Min item ratings: {min_item}")

print("\n[4/4] Ghi file...")

con.execute(
    """
    COPY ratings
    TO ?
    WITH (
        HEADER,
        DELIMITER ','
    )
    """,
    [str(OUTPUT)]
)

print(f"\nĐã tạo thành công:")
print(OUTPUT)

con.close()
