import json
import pyodbc
from datetime import datetime, timezone

# -----------------------------
# Configuration
# -----------------------------
conn_str = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    "SERVER=sfas-observations.database.windows.net,1433;"
    "DATABASE=observations;"
    "UID=CloudSA483abf1a;"
    "PWD=Password123;"
    "Encrypt=yes;"
    "TrustServerCertificate=no;"
    "Connection Timeout=30;"
)

# # -----------------------------
# # Create table (run once)
# # -----------------------------
# def create_table():
#     conn = pyodbc.connect(conn_str)
#     cursor = conn.cursor()

#     cursor.execute("""
#         IF NOT EXISTS (
#             SELECT * FROM sysobjects WHERE name='ext_forecasts' AND xtype='U'
#         )
#         CREATE TABLE ext_forecasts (
#             station_id VARCHAR(50) NOT NULL,
#             dt DATETIMEOFFSET NOT NULL,
#             param VARCHAR(50) NULL,

#             val FLOAT NULL,
#             upper FLOAT NULL,
#             lower FLOAT NULL,

#             last_updated DATETIMEOFFSET DEFAULT SYSDATETIMEOFFSET(),

#             CONSTRAINT PK_ext_forecasts PRIMARY KEY (station_id, dt)
#         );
#     """)

#     conn.commit()
#     conn.close()
#     print("Table ready.")

# -----------------------------
# Helper: parse ISO time
# -----------------------------
def parse_time(t):
    return datetime.fromisoformat(t).replace(tzinfo=timezone.utc)

# -----------------------------
# Upload JSON
# -----------------------------
def upload_forecast_json(filename):
    try:
        print(f"Opening {filename}...")
        with open(filename, "r") as f:
            data = json.load(f)

        times = data["time"]
        stations = data["stations"]

        conn = pyodbc.connect(conn_str)
        cursor = conn.cursor()

        total_rows = 0

        for station in stations:
            sid = station["sid"]
            vals = station["val"]

            uppers = station.get("upper", [None] * len(vals))
            lowers = station.get("lower", [None] * len(vals))

            for i in range(len(times)):
                dt_str = times[i]
                dt = parse_time(dt_str)

                val = vals[i]
                upper = uppers[i] if i < len(uppers) else None
                lower = lowers[i] if i < len(lowers) else None

                param = None  # placeholder for now

                cursor.execute("""
                    MERGE ext_forecast AS target
                    USING (VALUES (?, ?, ?, ?, ?, ?)) AS source
                        (station_id, dt, param, val, upper, lower)
                    ON target.station_id = source.station_id
                       AND target.dt = source.dt

                    WHEN MATCHED THEN
                        UPDATE SET
                            param = source.param,
                            val = source.val,
                            upper = source.upper,
                            lower = source.lower,
                            last_updated = SYSDATETIMEOFFSET()

                    WHEN NOT MATCHED THEN
                        INSERT (station_id, dt, param, val, upper, lower)
                        VALUES (source.station_id, source.dt, source.param,
                                source.val, source.upper, source.lower);
                """, sid, dt, param, val, upper, lower)

                total_rows += 1

                if total_rows % 500 == 0:
                    conn.commit()
                    print(f"{total_rows} rows processed...")

        conn.commit()
        conn.close()

        print(f"Upload complete! Total rows processed: {total_rows}")

    except Exception as e:
        print(f"Error: {e}")

# -----------------------------
# Run
# -----------------------------
if __name__ == "__main__":
    upload_forecast_json("forecast/forecast.json")