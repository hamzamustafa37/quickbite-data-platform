from sqlalchemy import inspect

from app.database.connection import engine, Base
from app.models.customer import CustomerDB
from app.models.product import ProductDB
from app.models.order import OrderDB

# Register and create database tables

Base.metadata.create_all(bind=engine)

print("Registered tables:", list(Base.metadata.tables.keys()))
print("Database tables:", inspect(engine).get_table_names())

print("All three tables created successfully!")