import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base


# Load environment variables
load_dotenv()

# Get the database URL from .env
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL is missing from .env")


def connection_options(env):
    options = {"connect_timeout": 10}
    if env.get("RENDER_SERVICE_ID") == "srv-dc6megu8bjmc738fnfh0":
        # The staging CA is mounted as a Render secret file, not a laptop path.
        options.update(sslmode="verify-full", sslrootcert="/etc/secrets/staging-db-ca.crt")
    return options


# Create database connection
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    connect_args=connection_options(os.environ)
)


# Create database session
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


# Base class for database models
Base = declarative_base()


# Provide a database session to API endpoints
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()