from celery import Celery
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import os
import csv
import json
from datetime import datetime
from typing import List, Dict
import time
from dotenv import load_dotenv
import google.generativeai as genai
from statistics import median

load_dotenv()

# Celery setup
app = Celery(
    'worker',
    broker=os.getenv("REDIS_URL", "redis://localhost:6379/0"),
    backend=os.getenv("REDIS_URL", "redis://localhost:6379/0")
)

# Database setup
DATABASE_URL = os.getenv("DATABASE_URL")
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Gemini API setup
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=GEMINI_API_KEY)

from backend.models import Job, Transaction, JobSummary

# ============== DATA CLEANING FUNCTIONS ==============

def parse_date(date_str):
    """Parse mixed date formats to ISO 8601"""
    if not date_str:
        return None
    
    date_str = date_str.strip()
    
    # Try different formats
    formats = [
        "%d-%m-%Y",      # 04-09-2024
        "%Y/%m/%d",      # 2024/02/05
        "%Y-%m-%d",      # 2024-07-15
        "%Y-%m-%d %H:%M:%S"
    ]
    
    for fmt in formats:
        try:
            parsed = datetime.strptime(date_str, fmt)
            return parsed.strftime("%Y-%m-%d")
        except ValueError:
            continue
    
    return date_str  # Return as-is if can't parse

def clean_amount(amount_str):
    """Clean amount by removing $ and converting to float"""
    if not amount_str:
        return 0.0
    
    amount_str = str(amount_str).strip()
    amount_str = amount_str.replace("$", "").replace(",", "")
    
    try:
        return float(amount_str)
    except ValueError:
        return 0.0

def clean_currency(currency):
    """Normalize currency to uppercase"""
    if not currency:
        return "INR"
    return currency.strip().upper()

def clean_status(status):
    """Normalize status to uppercase"""
    if not status:
        return "PENDING"
    return status.strip().upper()

def remove_duplicates(rows):
    """Remove exact duplicate rows"""
    seen = set()
    cleaned_rows = []
    
    for row in rows:
        # Create tuple of values for comparison
        row_tuple = tuple(row.values())
        if row_tuple not in seen:
            seen.add(row_tuple)
            cleaned_rows.append(row)
    
    return cleaned_rows

# ============== ANOMALY DETECTION ==============

def detect_anomalies(transactions, db):
    """Flag transactions as anomalies"""
    
    # Get median by account
    account_medians = {}
    for txn in transactions:
        account_id = txn.account_id
        if account_id not in account_medians:
            account_medians[account_id] = []
        account_medians[account_id].append(txn.amount)
    
    # Calculate medians
    for account_id in account_medians:
        account_medians[account_id] = median(account_medians[account_id]) if account_medians[account_id] else 0
    
    # Domestic brands (India-only)
    domestic_brands = ["Swiggy", "Ola", "IRCTC"]
    
    # Flag anomalies
    for txn in transactions:
        reasons = []
        
        # Check 3x median rule
        if account_id in account_medians:
            median_amount = account_medians[txn.account_id]
            if median_amount > 0 and txn.amount > 3 * median_amount:
                reasons.append(f"Amount {txn.amount} exceeds 3x account median {median_amount}")
        
        # Check USD with domestic merchant
        if txn.currency == "USD":
            for brand in domestic_brands:
                if brand.lower() in txn.merchant.lower():
                    reasons.append(f"USD currency with domestic merchant {txn.merchant}")
        
        if reasons:
            txn.is_anomaly = True
            txn.anomaly_reason = " | ".join(reasons)

# ============== LLM FUNCTIONS ==============

def call_gemini_with_retry(prompt, max_retries=3):
    """Call Gemini API with exponential backoff retry"""
    
    for attempt in range(max_retries):
        try:
            model = genai.GenerativeModel("gemini-1.5-flash")
            response = model.generate_content(prompt)
            return response.text
        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt  # Exponential backoff: 1s, 2s, 4s
                time.sleep(wait_time)
            else:
                return None

def classify_transactions(transactions):
    """Use LLM to classify transactions without categories"""
    
    # Group transactions needing classification
    to_classify = [t for t in transactions if not t.category]
    
    if not to_classify:
        return
    
    # Batch classify (don't make one call per row)
    batch_size = 10
    for i in range(0, len(to_classify), batch_size):
        batch = to_classify[i:i+batch_size]
        
        # Create prompt with batch
        prompt = f"""Classify these transactions into categories: Food, Shopping, Travel, Transport, Utilities, Cash Withdrawal, Entertainment, or Other.

Respond with ONLY a JSON array like: [{{"merchant": "Amazon", "category": "Shopping"}}, ...]

Transactions:
"""
        for txn in batch:
            prompt += f"\n- Merchant: {txn.merchant}, Amount: {txn.amount} {txn.currency}"
        
        response = call_gemini_with_retry(prompt)
        
        if response:
            try:
                # Parse JSON response
                categories = json.loads(response)
                
                # Map back to transactions
                for item in categories:
                    for txn in batch:
                        if txn.merchant.lower() == item.get("merchant", "").lower():
                            txn.category = item.get("category", "Other")
                            txn.llm_category = item.get("category", "Other")
            except json.JSONDecodeError:
                # If parsing fails, mark as llm_failed
                for txn in batch:
                    txn.llm_failed = True

def generate_narrative_summary(transactions, db):
    """Generate LLM narrative summary"""
    
    # Calculate stats
    total_inr = sum(t.amount for t in transactions if t.currency == "INR")
    total_usd = sum(t.amount for t in transactions if t.currency == "USD")
    
    # Top merchants
    merchant_spend = {}
    for txn in transactions:
        if txn.merchant not in merchant_spend:
            merchant_spend[txn.merchant] = 0
        merchant_spend[txn.merchant] += txn.amount
    
    top_merchants = sorted(merchant_spend.items(), key=lambda x: x[1], reverse=True)[:3]
    
    # Anomaly count
    anomaly_count = sum(1 for t in transactions if t.is_anomaly)
    
    # Create summary prompt
    prompt = f"""Create a JSON summary of these financial transactions. Include:
- Total spend in INR: {total_inr}
- Total spend in USD: {total_usd}
- Top 3 merchants: {[m[0] for m in top_merchants]}
- Number of anomalies: {anomaly_count}

Respond with ONLY this JSON format:
{{
  "narrative": "2-3 sentence spending summary",
  "risk_level": "low/medium/high"
}}
"""
    
    response = call_gemini_with_retry(prompt)
    
    if response:
        try:
            summary_data = json.loads(response)
            return {
                "total_spend_inr": total_inr,
                "total_spend_usd": total_usd,
                "top_merchants": [{"merchant": m[0], "amount": m[1]} for m in top_merchants],
                "anomaly_count": anomaly_count,
                "narrative": summary_data.get("narrative", ""),
                "risk_level": summary_data.get("risk_level", "medium")
            }
        except json.JSONDecodeError:
            pass
    
    # Fallback summary if LLM fails
    return {
        "total_spend_inr": total_inr,
        "total_spend_usd": total_usd,
        "top_merchants": [{"merchant": m[0], "amount": m[1]} for m in top_merchants],
        "anomaly_count": anomaly_count,
        "narrative": f"Spent {total_inr} INR and {total_usd} USD across {len(transactions)} transactions with {anomaly_count} anomalies.",
        "risk_level": "high" if anomaly_count > 5 else "medium" if anomaly_count > 0 else "low"
    }

# ============== MAIN TASK ==============

@app.task
def process_transactions_job(job_id, rows):
    """Main Celery task to process transactions"""
    
    db = SessionLocal()
    
    try:
        # Get job
        job = db.query(Job).filter(Job.id == job_id).first()
        job.status = "processing"
        db.commit()
        
        # Step 1: Data Cleaning
        cleaned_rows = remove_duplicates(rows)
        
        transactions = []
        for row in cleaned_rows:
            txn = Transaction(
                job_id=job_id,
                txn_id=row.get("txn_id", "").strip() or None,
                date=parse_date(row.get("date", "")),
                merchant=row.get("merchant", "").strip(),
                amount=clean_amount(row.get("amount", "")),
                currency=clean_currency(row.get("currency", "")),
                status=clean_status(row.get("status", "")),
                category=row.get("category", "").strip() or None,
                account_id=row.get("account_id", "").strip(),
                notes=row.get("notes", "").strip() or None,
                is_anomaly=False
            )
            transactions.append(txn)
        
        # Step 2: Anomaly Detection
        detect_anomalies(transactions, db)
        
        # Step 3: LLM Classification
        classify_transactions(transactions)
        
        # Step 4: LLM Narrative Summary
        summary_data = generate_narrative_summary(transactions, db)
        
        # Save all to database
        db.add_all(transactions)
        db.commit()
        
        # Create summary
        job_summary = JobSummary(
            job_id=job_id,
            total_spend_inr=summary_data["total_spend_inr"],
            total_spend_usd=summary_data["total_spend_usd"],
            top_merchants=summary_data["top_merchants"],
            anomaly_count=summary_data["anomaly_count"],
            narrative=summary_data["narrative"],
            risk_level=summary_data["risk_level"]
        )
        db.add(job_summary)
        
        # Update job
        job.status = "completed"
        job.row_count_clean = len(transactions)
        job.completed_at = datetime.utcnow()
        
        db.commit()
        
    except Exception as e:
        job.status = "failed"
        job.error_message = str(e)
        db.commit()
    
    finally:
        db.close()