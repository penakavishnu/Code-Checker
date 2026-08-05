df = orders.filter(
    F.col("amount") > 100
)

df.cache()