from fastapi import FastAPI, UploadFile, File, HTTPException, Query, Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
import csv
import io
import os
from dotenv import load_dotenv
from datetime import datetime
from typing import Optional

from backend.models import Base, Job, Transaction, JobSummary
from worker.tasks import process_transactions_job

load_dotenv()

# Database setup
DATABASE_URL = os.getenv("DATABASE_URL")
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Transaction Processing Pipeline")

# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ============== ENDPOINTS ==============

@app.post("/jobs/upload")
async def upload_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Upload CSV file and start processing job"""
    try:
        # Read CSV file
        contents = await file.read()
        csv_data = contents.decode('utf-8')
        csv_reader = csv.DictReader(io.StringIO(csv_data))
        rows = list(csv_reader)
        
        if not rows:
            raise HTTPException(status_code=400, detail="CSV file is empty")
        
        # Create Job record
        job = Job(
            filename=file.filename,
            status="pending",
            row_count_raw=len(rows)
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        
        # Enqueue processing task
        process_transactions_job.delay(job.id, rows)
        
        return {
            "job_id": job.id,
            "message": "Job created and queued for processing",
            "filename": file.filename,
            "row_count": len(rows)
        }
    
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/jobs/{job_id}/status")
async def get_job_status(job_id: int, db: Session = Depends(get_db)):
    """Get current status of a job"""
    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        
        response = {
            "id": job.id,
            "filename": job.filename,
            "status": job.status,
            "row_count_raw": job.row_count_raw,
            "row_count_clean": job.row_count_clean,
            "created_at": job.created_at,
            "completed_at": job.completed_at
        }
        
        # Add summary if job is completed
        if job.status == "completed" and job.summary:
            response["summary"] = {
                "total_spend_inr": job.summary.total_spend_inr,
                "total_spend_usd": job.summary.total_spend_usd,
                "top_merchants": job.summary.top_merchants,
                "anomaly_count": job.summary.anomaly_count,
                "risk_level": job.summary.risk_level
            }
        
        return response
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/jobs/{job_id}/results")
async def get_job_results(job_id: int, db: Session = Depends(get_db)):
    """Get full results of a completed job"""
    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        
        if job.status != "completed":
            raise HTTPException(
                status_code=400, 
                detail=f"Job is still {job.status}. Please try again later."
            )
        
        # Get all transactions
        transactions = db.query(Transaction).filter(Transaction.job_id == job_id).all()
        
        # Get summary
        summary = db.query(JobSummary).filter(JobSummary.job_id == job_id).first()
        
        result = {
            "job_id": job.id,
            "status": job.status,
            "filename": job.filename,
            "row_count_raw": job.row_count_raw,
            "row_count_clean": job.row_count_clean,
            "transactions": [
                {
                    "txn_id": t.txn_id,
                    "date": t.date,
                    "merchant": t.merchant,
                    "amount": t.amount,
                    "currency": t.currency,
                    "status": t.status,
                    "category": t.category,
                    "account_id": t.account_id,
                    "is_anomaly": t.is_anomaly,
                    "anomaly_reason": t.anomaly_reason,
                    "llm_category": t.llm_category
                }
                for t in transactions
            ],
            "summary": {
                "total_spend_inr": summary.total_spend_inr,
                "total_spend_usd": summary.total_spend_usd,
                "top_merchants": summary.top_merchants,
                "anomaly_count": summary.anomaly_count,
                "narrative": summary.narrative,
                "risk_level": summary.risk_level
            } if summary else None
        }
        
        return result
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/jobs")
async def list_jobs(status: Optional[str] = Query(None), db: Session = Depends(get_db)):
    """List all jobs with optional status filter"""
    try:
        query = db.query(Job)
        
        if status:
            query = query.filter(Job.status == status)
        
        jobs = query.order_by(Job.created_at.desc()).all()
        
        return [
            {
                "id": job.id,
                "filename": job.filename,
                "status": job.status,
                "row_count_raw": job.row_count_raw,
                "row_count_clean": job.row_count_clean,
                "created_at": job.created_at
            }
            for job in jobs
        ]
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}