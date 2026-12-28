
import csv
import sys
from pathlib import Path
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from getpass import getpass

import mysql.connector


# --------------------------------------------------
# TerraPulse: Market Price CSV -> MySQL importer
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = PROJECT_ROOT / "data" / "processed" / "market_prices.csv"

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "",  # Enter securely when prompted below
    "database": "terrapulse_db",
}

REQUIRED_COLUMNS = {
    "district_id",
    "market_name",
    "commodity",
    "variety",
    "min_price",
    "modal_price",
    "max_price",
    "source_id",
}

KEY_COLUMNS = (
    "district_id",
    "market_name",
    "observation_date",
    "commodity",
    "variety",
)


def clean(value):
    if value is None:
        return None
    value = value.strip()
    return value if value else None


def parse_decimal(value, field, row_number, nullable=False):
    value = clean(value)

    if value is None:
        if nullable:
            return None
        raise ValueError(
            f"Row {row_number}: {field} cannot be empty."
        )

    try:
        number = Decimal(value)
    except InvalidOperation:
        raise ValueError(
            f"Row {row_number}: invalid {field}: {value!r}"
        )

    if not number.is_finite():
        raise ValueError(
            f"Row {row_number}: {field} must be finite."
        )

    return number


def parse_date(row, row_number):
    value = clean(row.get("date")) or clean(
        row.get("observation_date")
    )

    if not value:
        raise ValueError(
            f"Row {row_number}: date is missing."
        )

    try:
        return datetime.strptime(value[:10], "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(
            f"Row {row_number}: invalid date {value!r}; "
            "expected YYYY-MM-DD."
        )


def parse_timestamp(value, row_number):
    value = clean(value)

    if not value:
        return datetime.now(timezone.utc).replace(tzinfo=None)

    try:
        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed.astimezone(timezone.utc).replace(tzinfo=None)

    except ValueError:
        raise ValueError(
            f"Row {row_number}: invalid retrieved_at_utc "
            f"timestamp {value!r}."
        )


def main():
    if not CSV_PATH.exists():
        raise FileNotFoundError(
            f"CSV not found: {CSV_PATH}"
        )

    DB_CONFIG["password"] = getpass(
        "Enter MySQL root password: "
    )

    # Read and validate CSV headers.
    with CSV_PATH.open(
        "r", newline="", encoding="utf-8-sig"
    ) as file:
        reader = csv.DictReader(file)
        headers = set(reader.fieldnames or [])

        missing = REQUIRED_COLUMNS - headers
        if missing:
            raise ValueError(
                f"CSV is missing required columns: "
                f"{sorted(missing)}"
            )

        if not ({"date", "observation_date"} & headers):
            raise ValueError(
                "CSV must contain 'date' or 'observation_date'."
            )

        rows = list(reader)

    if not rows:
        raise ValueError("The market-price CSV is empty.")

    print(f"CSV records found: {len(rows)}")

    connection = mysql.connector.connect(**DB_CONFIG)
    cursor = connection.cursor(dictionary=True)

    try:
        # Validate references against the actual database.
        cursor.execute("SELECT district_id FROM districts")
        valid_districts = {
            row["district_id"] for row in cursor.fetchall()
        }

        cursor.execute("SELECT source_id FROM data_sources")
        valid_sources = {
            row["source_id"] for row in cursor.fetchall()
        }

        prepared = []
        seen_keys = set()

        for index, row in enumerate(rows, start=2):
            district_id = clean(row.get("district_id"))
            market_name = clean(row.get("market_name"))
            commodity = clean(row.get("commodity"))
            variety = clean(row.get("variety"))
            source_id = clean(row.get("source_id"))

            if not all([
                district_id, market_name,
                commodity, variety, source_id
            ]):
                raise ValueError(
                    f"CSV row {index}: a required key field "
                    "is empty, including variety."
                )

            if district_id not in valid_districts:
                raise ValueError(
                    f"CSV row {index}: unknown district "
                    f"{district_id!r}."
                )

            if source_id not in valid_sources:
                raise ValueError(
                    f"CSV row {index}: unknown source "
                    f"{source_id!r}."
                )

            observation_date = parse_date(row, index)

            min_price = parse_decimal(
                row.get("min_price"), "min_price", index
            )
            modal_price = parse_decimal(
                row.get("modal_price"), "modal_price", index
            )
            max_price = parse_decimal(
                row.get("max_price"), "max_price", index
            )
            arrivals = parse_decimal(
                row.get("arrivals_qt"),
                "arrivals_qt",
                index,
                nullable=True,
            )

            if not (
                min_price <= modal_price <= max_price
            ):
                raise ValueError(
                    f"CSV row {index}: prices must satisfy "
                    "min_price <= modal_price <= max_price."
                )

            if arrivals is not None and arrivals < 0:
                raise ValueError(
                    f"CSV row {index}: arrivals_qt cannot be negative."
                )

            key = (
                district_id,
                market_name,
                observation_date,
                commodity,
                variety,
            )

            if key in seen_keys:
                raise ValueError(
                    f"Duplicate CSV observation key at row {index}: "
                    f"{key}"
                )

            seen_keys.add(key)

            prepared.append((
                district_id,
                market_name,
                observation_date,
                commodity,
                variety,
                min_price,
                modal_price,
                max_price,
                arrivals,
                None,  # price_unit: not assumed from the CSV
                None,  # aggregation_period: not assumed
                source_id,
                clean(row.get("source_file")),
                parse_timestamp(
                    row.get("retrieved_at_utc"), index
                ),
            ))

        print("CSV validation passed.")
        print(f"Validated records: {len(prepared)}")

        # Safety check: this initial importer expects an empty table.
        cursor.execute(
            "SELECT COUNT(*) AS total FROM market_prices"
        )
        existing_count = cursor.fetchone()["total"]

        if existing_count != 0:
            raise RuntimeError(
                f"market_prices already contains {existing_count} "
                "records. Import stopped to avoid duplicate imports."
            )

        insert_sql = """
            INSERT INTO market_prices (
                district_id,
                market_name,
                observation_date,
                commodity,
                variety,
                min_price,
                modal_price,
                max_price,
                arrivals_qt,
                price_unit,
                aggregation_period,
                source_id,
                source_file,
                retrieved_at_utc
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s
            )
        """

        cursor.executemany(insert_sql, prepared)
        connection.commit()

        cursor.execute(
            "SELECT COUNT(*) AS total FROM market_prices"
        )
        final_count = cursor.fetchone()["total"]

        if final_count != len(prepared):
            raise RuntimeError(
                f"Expected {len(prepared)} rows, "
                f"but database contains {final_count}."
            )

        print("\nMARKET PRICE IMPORT SUCCESSFUL")
        print(f"Rows imported: {len(prepared)}")
        print(f"Rows in database: {final_count}")

    except Exception:
        connection.rollback()
        print(
            "\nIMPORT FAILED. Transaction rolled back; "
            "check the error above."
        )
        raise

    finally:
        cursor.close()
        connection.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"\nERROR: {error}")
        sys.exit(1)
