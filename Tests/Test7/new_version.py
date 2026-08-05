df.write.partitionBy(
    "date",
    "customer_id"
).parquet(path)