from pathlib import Path
import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"

recommendations = pd.read_parquet(
    DATA / "explained_recommendations.parquet"
)

with duckdb.connect(
    str(DATA / "retail.duckdb"),
    read_only=True
) as con:

    products = con.execute("""
        SELECT
            PRODUCT_ID,
            DEPARTMENT,
            COMMODITY_DESC,
            BRAND
        FROM product
    """).df()

enriched = recommendations.merge(
    products,
    on="PRODUCT_ID",
    how="left",
    validate="many_to_one"
)

enriched.to_parquet(
    DATA / "enriched_recommendations.parquet",
    index=False
)

print("Product enrichment completed.")
print(enriched.head().to_string(index=False))
