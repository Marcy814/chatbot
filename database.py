# backend/database.py
import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base

BASE_DIR = os.path.dirname(__file__)
DB_PATH = os.path.join(BASE_DIR, "app.db")
SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    future=True,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
Base = declarative_base()

def _ensure_users_columns():
    with engine.connect() as conn:
        exists = conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='users';")
        ).fetchone()
        if not exists:
            return
        cols = conn.execute(text("PRAGMA table_info(users);")).fetchall()
        present = {c[1] for c in cols}
        wanted = {
            "username": "TEXT",
            "email": "TEXT",
            "password_hash": "TEXT",
            "created_at": "TEXT",
            "last_login": "TEXT",
        }
        for name, coltype in wanted.items():
            if name not in present:
                conn.execute(text(f"ALTER TABLE users ADD COLUMN {name} {coltype};"))
        conn.commit()

def init_db():
    # IMPORTANT : enregistrer les modèles sur Base AVANT create_all
    import models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    _ensure_users_columns()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
