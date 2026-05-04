"""
Database engine, session factory, and Base for SQLAlchemy ORM.
Uses synchronous pyodbc driver with SQL Server Express.
"""
import pyodbc
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase

import config


class Base(DeclarativeBase):
    pass


def ensure_database_exists():
    """Check if the database exists on SQL Server; create it if it doesn't."""
    conn_str = (
        f"DRIVER={{{config.DB_DRIVER}}};"
        f"SERVER={config.DB_SERVER};"
        f"DATABASE=master;"
        f"Trusted_Connection=yes;"
    )
    try:
        conn = pyodbc.connect(conn_str, autocommit=True)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT database_id FROM sys.databases WHERE name = ?",
            config.DB_NAME,
        )
        if cursor.fetchone() is None:
            print(f"[Database] '{config.DB_NAME}' not found — creating...")
            cursor.execute(f"CREATE DATABASE [{config.DB_NAME}]")
            print(f"[Database] '{config.DB_NAME}' created successfully")
        else:
            print(f"[Database] '{config.DB_NAME}' already exists — skipping creation")
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"[Database] WARNING: Could not verify/create database: {e}")
        print("[Database] Continuing anyway — will fail later if DB is missing")


engine = create_engine(
    config.DATABASE_URL,
    echo=False,
    pool_size=20,
    max_overflow=30,
    pool_pre_ping=True,
    pool_timeout=30,
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def get_db():
    """Yield a DB session, rollback on error, close on exit."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db():
    """Create all tables if they don't exist."""
    from models.db_models import UserModel, SessionModel, SegmentModel, MovementModel, LearningCorrectionModel  # noqa
    Base.metadata.create_all(bind=engine)
    print("[Database] Tables initialized OK")
