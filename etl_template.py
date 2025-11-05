# import pandas as pd
# from sqlalchemy import create_engine, text
# from datetime import datetime

# # ====== 1️⃣ Database Connection ======
# # Change "etl_demo" to your desired database name (it must exist in MySQL)
# DB_URI = "mysql+pymysql://root:1234abcd@localhost:3307/etl_demo"
# engine = create_engine(DB_URI)

# # ====== 2️⃣ Extract ======
# csv_path = "data/orders.csv"   # path to your CSV
# df = pd.read_csv(csv_path)

# print("✅ Data Extracted:", df.shape, "rows")

# # ====== 3️⃣ Transform ======
# df.columns = [c.strip().lower() for c in df.columns]
# df = df.dropna(subset=["order_id", "customer_id", "product_id"])
# df["quantity"] = df["quantity"].fillna(0).astype(int)
# df["price"] = df["price"].fillna(0).astype(float)
# df["net_amount"] = df["quantity"] * df["price"]

# # Convert date and create time_key
# df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
# df["time_key"] = df["order_date"].dt.strftime("%Y%m%d").astype(int)

# print("✅ Data Transformed. Columns:", df.columns.tolist())

# # ====== 4️⃣ Create Tables (if not exist) ======
# with engine.begin() as conn:
#     conn.execute(text("""
#     CREATE TABLE IF NOT EXISTS dim_customer (
#         customer_key INT AUTO_INCREMENT PRIMARY KEY,
#         customer_id VARCHAR(50) UNIQUE,
#         valid_from DATETIME DEFAULT NOW(),
#         is_current BOOLEAN DEFAULT TRUE
#     );
#     """))
#     conn.execute(text("""
#     CREATE TABLE IF NOT EXISTS dim_product (
#         product_key INT AUTO_INCREMENT PRIMARY KEY,
#         product_id VARCHAR(50) UNIQUE,
#         valid_from DATETIME DEFAULT NOW(),
#         is_current BOOLEAN DEFAULT TRUE
#     );
#     """))
#     conn.execute(text("""
#     CREATE TABLE IF NOT EXISTS dim_time (
#         time_key INT PRIMARY KEY,
#         date DATE
#     );
#     """))
#     conn.execute(text("""
#     CREATE TABLE IF NOT EXISTS fact_sales (
#         sales_key INT AUTO_INCREMENT PRIMARY KEY,
#         order_id VARCHAR(50),
#         customer_key INT,
#         product_key INT,
#         time_key INT,
#         quantity INT,
#         unit_price DECIMAL(10,2),
#         net_amount DECIMAL(12,2),
#         load_dt DATETIME DEFAULT NOW(),
#         FOREIGN KEY (customer_key) REFERENCES dim_customer(customer_key),
#         FOREIGN KEY (product_key) REFERENCES dim_product(product_key),
#         FOREIGN KEY (time_key) REFERENCES dim_time(time_key)
#     );
#     """))

# print("✅ Database tables ready")

# # ====== 5️⃣ Load Dimensions ======
# with engine.begin() as conn:
#     customers = pd.DataFrame(df["customer_id"].unique(), columns=["customer_id"])
#     customers.to_sql("dim_customer", conn, if_exists="append", index=False, method="multi")

#     products = pd.DataFrame(df["product_id"].unique(), columns=["product_id"])
#     products.to_sql("dim_product", conn, if_exists="append", index=False, method="multi")

#     dim_time = pd.DataFrame({
#         "time_key": df["time_key"].unique(),
#         "date": df["order_date"].dt.date.unique()
#     })
#     dim_time.to_sql("dim_time", conn, if_exists="append", index=False, method="multi")

# print("✅ Dimensions loaded")

# # ====== 6️⃣ Resolve Surrogate Keys ======
# with engine.begin() as conn:
#     customer_map = pd.read_sql("SELECT customer_key, customer_id FROM dim_customer", conn)
#     product_map = pd.read_sql("SELECT product_key, product_id FROM dim_product", conn)
#     time_map = pd.read_sql("SELECT time_key FROM dim_time", conn)

# df["customer_id"] = df["customer_id"].astype(str)
# customer_map["customer_id"] = customer_map["customer_id"].astype(str)

# df = df.merge(customer_map, on="customer_id", how="left")
# df = df.merge(product_map, on="product_id", how="left")

# # ====== 7️⃣ Load Fact Table ======
# fact_cols = [
#     "order_id", "customer_key", "product_key",
#     "time_key", "quantity", "price", "net_amount"
# ]
# df_fact = df[fact_cols].rename(columns={"price": "unit_price"})

# with engine.begin() as conn:
#     df_fact.to_sql("fact_sales", conn, if_exists="append", index=False, method="multi")

# print("✅ Fact table loaded successfully!")

# # ====== 8️⃣ Verification ======
# with engine.connect() as conn:
#     result = conn.execute(text("SELECT COUNT(*) FROM fact_sales")).scalar()
#     print(f"📊 Total rows in fact_sales: {result}")

# -------------------------------------------------------
# Generalized ETL: CSV → MySQL (Star Schema with Surrogate Keys)
# -------------------------------------------------------

# -------------------------------------------------------
# Generalized ETL: CSV → MySQL (Star Schema with Surrogate Keys)
# Handles missing dates safely
# -------------------------------------------------------

import pandas as pd
from sqlalchemy import create_engine, text
from datetime import datetime

# ====== 1️⃣ Database Connection ======
DB_URI = "mysql+pymysql://root:1234abcd@localhost:3307/etl_demo"
engine = create_engine(DB_URI)

# ====== 2️⃣ Extract CSV ======
csv_path = "./data/orders.csv"   # path to your CSV
df = pd.read_csv(csv_path)
print("✅ Data Extracted:", df.shape, "rows")
print(df.head())

# ====== 3️⃣ Transform ======
# Clean column names
df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

# Detect numeric columns
numeric_cols = df.select_dtypes(include=["float64", "int64"]).columns.tolist()
df[numeric_cols] = df[numeric_cols].fillna(0)

# Detect date column automatically (first datetime-like column)
date_cols = df.select_dtypes(include=["object", "datetime"]).columns.tolist()
date_col = None
for col in date_cols:
    try:
        df[col] = pd.to_datetime(df[col], errors="coerce")
        if df[col].notna().any():  # Ensure at least one valid date
            date_col = col
            break
    except:
        continue

# Safely create time_key using nullable integer
if date_col:
    df["time_key"] = df[date_col].dt.strftime("%Y%m%d")
    df["time_key"] = pd.to_numeric(df["time_key"], errors="coerce").astype("Int64")

print("✅ Data Transformed. Columns:", df.columns.tolist())

# ====== 4️⃣ Create Dimension & Fact Tables ======
with engine.begin() as conn:
    # Dimensions: all non-numeric columns except time_key
    dim_cols = [c for c in df.columns if c not in numeric_cols and c != "time_key"]
    
    for col in dim_cols:
        conn.execute(text(f"""
        CREATE TABLE IF NOT EXISTS dim_{col} (
            {col}_key INT AUTO_INCREMENT PRIMARY KEY,
            {col} VARCHAR(255) UNIQUE,
            valid_from DATETIME DEFAULT NOW(),
            is_current BOOLEAN DEFAULT TRUE
        );
        """))

    # Time dimension
    if "time_key" in df.columns:
        conn.execute(text("""
        CREATE TABLE IF NOT EXISTS dim_time (
            time_key INT PRIMARY KEY,
            date DATE
        );
        """))

    # Fact table
    fact_columns = numeric_cols + ["time_key"] if "time_key" in df.columns else numeric_cols
    fact_cols_sql = ",\n".join([f"{c} DECIMAL(12,2)" if c in numeric_cols else f"{c} INT" for c in fact_columns])
    conn.execute(text(f"""
    CREATE TABLE IF NOT EXISTS fact_data (
        fact_key INT AUTO_INCREMENT PRIMARY KEY,
        {fact_cols_sql},
        load_dt DATETIME DEFAULT NOW()
    );
    """))

print("✅ Database tables ready")

# ====== 5️⃣ Load Dimension Tables ======
with engine.begin() as conn:
    for col in dim_cols:
        dim_data = pd.DataFrame(df[col].dropna().unique(), columns=[col])
        dim_data.to_sql(f"dim_{col}", conn, if_exists="append", index=False, method="multi")

    if "time_key" in df.columns:
        dim_time = pd.DataFrame({
            "time_key": df["time_key"].dropna().unique(),
            "date": df[date_col].dt.date.dropna().unique()
        })
        dim_time.to_sql("dim_time", conn, if_exists="append", index=False, method="multi")

print("✅ Dimensions loaded")

# ====== 6️⃣ Resolve Surrogate Keys ======
with engine.begin() as conn:
    for col in dim_cols:
        dim_map = pd.read_sql(f"SELECT {col}_key, {col} FROM dim_{col}", conn)
        df = df.merge(dim_map, on=col, how="left")
    
    if "time_key" in df.columns:
        time_map = pd.read_sql("SELECT time_key FROM dim_time", conn)

# ====== 7️⃣ Load Fact Table ======
fact_cols_final = [f"{c}_key" if c in dim_cols else c for c in dim_cols + numeric_cols]
if "time_key" in df.columns:
    fact_cols_final.append("time_key")

df_fact = df[fact_cols_final]

with engine.begin() as conn:
    df_fact.to_sql("fact_data", conn, if_exists="append", index=False, method="multi")

print("✅ Fact table loaded successfully!")

# ====== 8️⃣ Verification ======
with engine.connect() as conn:
    result = conn.execute(text("SELECT COUNT(*) FROM fact_data")).scalar()
    print(f"📊 Total rows in fact_data: {result}")
