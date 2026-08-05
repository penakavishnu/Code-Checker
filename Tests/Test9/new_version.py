datasource = glueContext.create_dynamic_frame.from_catalog(
    database="sales",
    table_name="orders",
    push_down_predicate="year='2026'"
)