from alembic import context

from database.store import Base, engine

with engine.begin() as conn:
    context.configure(connection=conn, target_metadata=Base.metadata)
    context.run_migrations()
