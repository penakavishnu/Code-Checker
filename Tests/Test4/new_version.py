count = df.groupBy("customer_id") \
    .agg(
        F.countDistinct("order_id")
    )