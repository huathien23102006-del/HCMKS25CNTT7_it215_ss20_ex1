from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DATABASE_URL = "mysql+pymysql://root:jay2007@localhost:3306/student_manager_db"

engine = create_engine(DATABASE_URL, echo = True)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()

def get_db():
    db = SessionLocal

    try:
        yield db
    finally:
        db.close()