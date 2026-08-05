from pyspark.sql import functions as F


df = orders.join(
    broadcast(customer_df),
    "customer_id"
)


df = df.filter(
    F.col("amount") >= 50
)