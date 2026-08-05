count = df.groupBy("customer_id") \
    .agg(
        F.count("order_id")
    )