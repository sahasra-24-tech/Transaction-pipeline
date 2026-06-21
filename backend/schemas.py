from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime

# ============== Job Schemas ==============

class JobCreate(BaseModel):
    filename: str

class JobStatus(BaseModel):
    id: int
    filename: str
    status: str
    row_count_raw: int
    row_count_clean: int
    created_at: datetime
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    
    class Config:
        from_attributes = True

class JobListResponse(BaseModel):
    id: int
    filename: str
    status: str
    row_count_raw: int
    row_count_clean: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# ============== Transaction Schemas ==============

class TransactionBase(BaseModel):
    txn_id: Optional[str] = None
    date: str
    merchant: str
    amount: float
    currency: str
    status: str
    category: Optional[str] = None
    account_id: str
    notes: Optional[str] = None

class Transaction(TransactionBase):
    id: int
    job_id: int
    is_anomaly: bool
    anomaly_reason: Optional[str] = None
    llm_category: Optional[str] = None
    llm_failed: bool
    
    class Config:
        from_attributes = True

# ============== Job Summary Schemas ==============

class JobSummaryResponse(BaseModel):
    id: int
    job_id: int
    total_spend_inr: float
    total_spend_usd: float
    top_merchants: Optional[List[Dict[str, Any]]] = None
    anomaly_count: int
    narrative: Optional[str] = None
    risk_level: Optional[str] = None
    
    class Config:
        from_attributes = True

# ============== Job Results Schemas ==============

class JobResults(BaseModel):
    job_id: int
    status: str
    transactions: List[Transaction]
    summary: Optional[JobSummaryResponse] = None
    
    class Config:
        from_attributes = True

class JobStatusWithSummary(BaseModel):
    id: int
    filename: str
    status: str
    row_count_raw: int
    row_count_clean: int
    created_at: datetime
    completed_at: Optional[datetime] = None
    summary: Optional[Dict[str, Any]] = None
    
    class Config:
        from_attributes = True