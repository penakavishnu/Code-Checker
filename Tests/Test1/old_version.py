from pyspark.sql import functions as F


df = orders.join(
    customer_df,
    "customer_id"
)


df = df.filter(
    F.col("amount") > 100
)