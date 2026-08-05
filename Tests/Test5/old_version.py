df = orders.filter(
    F.col("amount") > 100
)