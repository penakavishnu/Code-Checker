df = orders.join(
    broadcast(customer_df),
    "customer_id"
)