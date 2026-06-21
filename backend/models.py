from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, JSON, Text, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime

Base = declarative_base()

class Job(Base):
    __tablename__ = "jobs"
    
    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), index=True)
    status = Column(String(50), default="pending")  # pending, processing, completed, failed
    row_count_raw = Column(Integer, default=0)
    row_count_clean = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)
    
    # Relationships
    transactions = relationship("Transaction", back_populates="job", cascade="all, delete-orphan")
    summary = relationship("JobSummary", back_populates="job", uselist=False, cascade="all, delete-orphan")


class Transaction(Base):
    __tablename__ = "transactions"
    
    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), index=True)
    txn_id = Column(String(50), nullable=True)
    date = Column(String(50))  # ISO 8601 format after cleaning
    merchant = Column(String(255))
    amount = Column(Float)
    currency = Column(String(10))  # INR or USD
    status = Column(String(50))  # SUCCESS, FAILED, PENDING
    category = Column(String(100), nullable=True)
    account_id = Column(String(50))
    notes = Column(Text, nullable=True)
    
    # Anomaly fields
    is_anomaly = Column(Boolean, default=False)
    anomaly_reason = Column(Text, nullable=True)
    
    # LLM fields
    llm_category = Column(String(100), nullable=True)
    llm_raw_response = Column(Text, nullable=True)
    llm_failed = Column(Boolean, default=False)
    
    # Relationships
    job = relationship("Job", back_populates="transactions")


class JobSummary(Base):
    __tablename__ = "job_summaries"
    
    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), unique=True)
    total_spend_inr = Column(Float, default=0.0)
    total_spend_usd = Column(Float, default=0.0)
    top_merchants = Column(JSON, nullable=True)  # List of top 3 merchants
    anomaly_count = Column(Integer, default=0)
    narrative = Column(Text, nullable=True)  # 2-3 sentence summary
    risk_level = Column(String(20), nullable=True)  # low, medium, high
    
    # Relationships
    job = relationship("Job", back_populates="summary")