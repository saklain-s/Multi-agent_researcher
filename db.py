import os
from datetime import datetime
from typing import Any
from urllib.parse import quote_plus

from dotenv import load_dotenv
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

load_dotenv()


class Base(DeclarativeBase):
    pass


class Investigation(Base):
    __tablename__ = "investigations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    topic: Mapped[str] = mapped_column(String(500))
    depth: Mapped[str] = mapped_column(String(32))
    final_markdown: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    outputs: Mapped[list["AgentOutput"]] = relationship(back_populates="investigation", cascade="all, delete-orphan")
    sources: Mapped[list["Source"]] = relationship(back_populates="investigation", cascade="all, delete-orphan")


class AgentOutput(Base):
    __tablename__ = "agent_outputs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    investigation_id: Mapped[int] = mapped_column(ForeignKey("investigations.id"))
    agent_name: Mapped[str] = mapped_column(String(64))
    content: Mapped[str] = mapped_column(Text)
    investigation: Mapped[Investigation] = relationship(back_populates="outputs")


class Source(Base):
    __tablename__ = "sources"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    investigation_id: Mapped[int] = mapped_column(ForeignKey("investigations.id"))
    title: Mapped[str] = mapped_column(String(500))
    url: Mapped[str] = mapped_column(String(2000))
    content: Mapped[str] = mapped_column(Text)
    investigation: Mapped[Investigation] = relationship(back_populates="sources")


def database_url() -> str | None:
    configured = os.getenv("DATABASE_URL")
    if configured:
        return configured
    host = os.getenv("MYSQL_HOST")
    user = os.getenv("MYSQL_USER")
    password = os.getenv("MYSQL_PASSWORD", "")
    database = os.getenv("MYSQL_DATABASE")
    port = os.getenv("MYSQL_PORT", "3306")
    if not all((host, user, database)):
        return None
    return f"mysql+pymysql://{quote_plus(user)}:{quote_plus(password)}@{host}:{port}/{database}"


def save_investigation(topic: str, depth: str, result: dict[str, Any]) -> bool:
    url = database_url()
    if not url:
        return False
    engine = create_engine(url, pool_pre_ping=True)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    with session_factory() as session:
        investigation = Investigation(topic=topic, depth=depth, final_markdown=result["report"]["markdown"])
        session.add(investigation)
        for log in result.get("logs", []):
            if log.get("agent"):
                session.add(AgentOutput(investigation=investigation, agent_name=log["agent"], content=log["message"]))
        for source in result.get("sources", []):
            session.add(Source(investigation=investigation, title=source.get("title", ""), url=source.get("url", ""), content=source.get("content", "")))
        session.commit()
    return True
