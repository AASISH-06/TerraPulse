# Database setup status

## Supplied schema

The structure-only MySQL 8 export is [schema.sql](schema.sql). It creates
`terrapulse_db` and defines:

- `districts`
- `data_sources`
- `weather_daily`
- `crop_production`
- `market_prices`

Static verification confirmed:

- 5 tables
- 5 primary keys
- 2 named unique constraints
- 6 foreign-key relationships
- 9 named indexes
- InnoDB engine, `utf8mb4` character set, and `utf8mb4_0900_ai_ci` collation

The script contains no:

- `DROP DATABASE` or `DROP TABLE`
- `INSERT` or other data-loading statements
- database credentials
- private connection strings
- dump timestamps or machine-specific dump metadata

## Fresh-database setup

The schema may be reviewed in an isolated disposable database. It has not been
executed against a fresh database by this publication audit, so that is the
only setup-validation step not claimed here.

Use a local MySQL account that is authorized for the isolated database:

```powershell
mysql -u <local_mysql_user> -p < sql\schema.sql
```

Enter the password interactively; do not add it to the command or a tracked
file. Do not execute the script against the existing `terrapulse_db` unless
you have intentionally accepted the impact of the setup operation.

After any owner-authorized change to the schema, repeat static review and
fresh-database validation.
