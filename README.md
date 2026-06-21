# Transaction Processing Pipeline - AI-Powered Backend

A production-ready backend API that processes financial transactions, detects anomalies, and generates intelligent summaries using LLM classification.

## 🎯 Overview

This system accepts CSV files of raw financial transactions, processes them asynchronously through a job queue, uses an LLM to classify transactions and flag anomalies, and generates structured summary reports.

**Key Features:**
- ✅ Asynchronous job processing with Celery + Redis
- ✅ Data cleaning (mixed date formats, inconsistent casing, duplicates)
- ✅ Anomaly detection (statistical outliers, currency mismatches)
- ✅ LLM-powered transaction classification
- ✅ Comprehensive summary generation with risk assessment
- ✅ RESTful API with polling support
- ✅ PostgreSQL database persistence
- ✅ Docker containerization (one-command deployment)

## 🛠️ Tech Stack

| Component | Technology |
|-----------|-----------|
| API Framework | FastAPI |
| Database | PostgreSQL |
| Job Queue | Celery + Redis |
| LLM | Google Gemini 1.5 Flash |
| Containerization | Docker & Docker Compose |
| ORM | SQLAlchemy |

## 📋 Prerequisites

- Docker & Docker Compose (latest version)
- Google Gemini API Key (free tier)
- 4GB RAM minimum

## 🚀 Quick Start

### 1. Clone the Repository
```bash
git clone https://github.com/your-username/Transaction-pipeline.git
cd Transaction-pipeline
```

### 2. Set Environment Variables
Create `.env` file in project root:
```env
DATABASE_URL=postgresql://postgres:postgres@postgres:5432/transactions_db
REDIS_URL=redis://redis:6379/0
GEMINI_API_KEY=your_gemini_api_key_here
```

Get your free Gemini API key: https://ai.google.dev/

### 3. Start Everything
```bash
docker-compose up
```

The system will start:
- ✅ PostgreSQL on port 5432
- ✅ Redis on port 6379
- ✅ API on http://localhost:8000
- ✅ Celery Worker (background processing)

**Health Check:**
```bash
curl http://localhost:8000/health
```

Response: `{"status": "healthy"}`

---

## 📡 API Endpoints

### 1. Upload CSV for Processing
**POST** `/jobs/upload`

Upload a CSV file to start processing:
```bash
curl -F "file=@transactions.csv" http://localhost:8000/jobs/upload
```

**Response:**
```json
{
  "job_id": 1,
  "message": "Job created and queued for processing",
  "filename": "transactions.csv",
  "row_count": 95
}
```

---

### 2. Check Job Status
**GET** `/jobs/{job_id}/status`

Check the status of a processing job:
```bash
curl http://localhost:8000/jobs/1/status
```

**Response (Processing):**
```json
{
  "id": 1,
  "filename": "transactions.csv",
  "status": "processing",
  "row_count_raw": 95,
  "row_count_clean": 0,
  "created_at": "2026-06-21T07:17:00.968016",
  "completed_at": null
}
```

**Response (Completed):**
```json
{
  "id": 1,
  "filename": "transactions.csv",
  "status": "completed",
  "row_count_raw": 95,
  "row_count_clean": 85,
  "created_at": "2026-06-21T07:17:00.968016",
  "completed_at": "2026-06-21T07:17:19.611229",
  "summary": {
    "total_spend_inr": 1339923.00,
    "total_spend_usd": 74185.14,
    "top_merchants": [
      {"merchant": "IRCTC", "amount": 450697.69},
      {"merchant": "Jio Recharge", "amount": 270255.97},
      {"merchant": "Flipkart", "amount": 227539.88}
    ],
    "anomaly_count": 5,
    "risk_level": "medium"
  }
}
```

---

### 3. Get Full Results
**GET** `/jobs/{job_id}/results`

Retrieve complete processed transactions and analysis:
```bash
curl http://localhost:8000/jobs/1/results
```

**Response:**
```json
{
  "job_id": 1,
  "status": "completed",
  "filename": "transactions.csv",
  "row_count_raw": 95,
  "row_count_clean": 85,
  "transactions": [
    {
      "txn_id": "TXN1065",
      "date": "2024-09-04",
      "merchant": "Flipkart",
      "amount": 10882.55,
      "currency": "INR",
      "status": "SUCCESS",
      "category": "Shopping",
      "account_id": "ACC003",
      "is_anomaly": false,
      "anomaly_reason": null,
      "llm_category": null
    },
    {
      "txn_id": "TXN2001",
      "date": "2024-07-15",
      "merchant": "Flipkart",
      "amount": 146100.68,
      "currency": "INR",
      "status": "SUCCESS",
      "category": null,
      "account_id": "ACC005",
      "is_anomaly": true,
      "anomaly_reason": "Amount 146100.68 exceeds 3x account median 8962.1",
      "llm_category": null
    }
  ],
  "summary": {
    "total_spend_inr": 1339923.00,
    "total_spend_usd": 74185.14,
    "top_merchants": [
      {"merchant": "IRCTC", "amount": 450697.69},
      {"merchant": "Jio Recharge", "amount": 270255.97},
      {"merchant": "Flipkart", "amount": 227539.88}
    ],
    "anomaly_count": 5,
    "narrative": "Spent 1339923 INR and 74185 USD across 85 transactions with 5 anomalies.",
    "risk_level": "medium"
  }
}
```

---

### 4. List All Jobs
**GET** `/jobs?status=completed`

List jobs with optional status filtering:
```bash
# List all jobs
curl http://localhost:8000/jobs

# Filter by status
curl "http://localhost:8000/jobs?status=completed"
curl "http://localhost:8000/jobs?status=processing"
```

**Response:**
```json
[
  {
    "id": 1,
    "filename": "transactions.csv",
    "status": "completed",
    "row_count_raw": 95,
    "row_count_clean": 85,
    "created_at": "2026-06-21T07:17:00.968016"
  }
]
```

---

## 📊 Processing Pipeline

### Data Flow:
1. **Upload** → CSV file received via API
2. **Queue** → Job stored in database, task enqueued to Celery
3. **Clean** → Normalize dates, amounts, status, remove duplicates
4. **Detect** → Flag anomalies (3x median, currency mismatches)
5. **Classify** → Use LLM to categorize unclassified transactions
6. **Summarize** → Generate narrative and risk assessment via LLM
7. **Store** → Persist all data to PostgreSQL
8. **Retrieve** → API returns results via polling

### Anomaly Detection Rules:
- ✅ **Statistical Outlier**: Amount > 3× account median
- ✅ **Currency Mismatch**: USD currency with domestic-only brands (Swiggy, Ola, IRCTC)

### LLM Classification:
Categories: Food, Shopping, Travel, Transport, Utilities, Cash Withdrawal, Entertainment, Other

---

## 🗂️ Project Structure

```
Transaction-pipeline/
├── backend/
│   ├── __init__.py
│   ├── main.py          # FastAPI app & endpoints
│   ├── models.py        # SQLAlchemy ORM models
│   └── schemas.py       # Pydantic request/response schemas
├── worker/
│   ├── __init__.py
│   └── tasks.py         # Celery tasks (data processing, LLM calls)
├── docker/
│   └── Dockerfile       # Container image definition
├── docker-compose.yml   # Multi-service orchestration
├── requirements.txt     # Python dependencies
├── .env                 # Environment variables (not in git)
└── README.md           # This file
```

---

## 🔧 Development

### View Logs
```bash
docker-compose logs -f api
docker-compose logs -f worker
docker-compose logs -f postgres
```

### Stop Services
```bash
docker-compose down
```

### Rebuild Images (after code changes)
```bash
docker-compose up --build
```

### Access PostgreSQL
```bash
docker exec -it txn_postgres psql -U postgres -d transactions_db
```

### Access Redis CLI
```bash
docker exec -it txn_redis redis-cli
```

---

## 📈 Performance

| Metric | Value |
|--------|-------|
| Data Cleaning | ~0.5s for 95 rows |
| Anomaly Detection | ~1s for 95 rows |
| LLM Classification (batched) | ~3-5s for 95 rows |
| Summary Generation | ~2s |
| **Total Processing** | **~7-10s** |

---

## 🐛 Troubleshooting

### API won't start
```bash
# Check logs
docker-compose logs api

# Common issues:
# - Port 8000 already in use
# - DATABASE_URL not set in .env
# - PostgreSQL not ready
```

### Worker not processing
```bash
# Check worker logs
docker-compose logs worker

# Verify Redis connection
docker exec txn_redis redis-cli ping
```

### Database errors
```bash
# Reset database
docker-compose down -v
docker-compose up
```

---

## 🔐 Security Notes

- ⚠️ **DO NOT** commit `.env` file (it's in `.gitignore`)
- ⚠️ **Use strong passwords** in production
- ⚠️ **Enable HTTPS** when deploying to production
- ⚠️ **Rotate API keys** regularly

---

## 📝 Example Workflow

```bash
# 1. Start system
docker-compose up

# 2. Upload CSV
JOB_ID=$(curl -s -F "file=@transactions.csv" http://localhost:8000/jobs/upload | jq -r '.job_id')
echo "Job ID: $JOB_ID"

# 3. Poll status every 2 seconds
while true; do
  STATUS=$(curl -s http://localhost:8000/jobs/$JOB_ID/status | jq -r '.status')
  echo "Status: $STATUS"
  if [ "$STATUS" = "completed" ]; then
    break
  fi
  sleep 2
done

# 4. Get results
curl http://localhost:8000/jobs/$JOB_ID/results | jq '.'
```

---

## 📚 CSV Format

Expected columns:
- `txn_id` - Transaction ID (some may be empty)
- `date` - DD-MM-YYYY or YYYY/MM/DD format
- `merchant` - Merchant name
- `amount` - Numeric amount (may have $ prefix)
- `currency` - INR or USD (case-insensitive)
- `status` - SUCCESS, FAILED, or PENDING (case-insensitive)
- `category` - Spending category (optional)
- `account_id` - Account reference
- `notes` - Free text notes

**Example:**
```csv
txn_id,date,merchant,amount,currency,status,category,account_id,notes
TXN1001,15-03-2024,Amazon,5000.00,INR,SUCCESS,Shopping,ACC001,
TXN1002,2024/06/20,Swiggy,$1500.50,inr,success,Food,ACC002,SUSPICIOUS
```

---

## 📞 Support

For issues or questions:
1. Check Docker logs: `docker-compose logs -f`
2. Verify `.env` configuration
3. Ensure ports 5432, 6379, 8000 are available
4. Check Google Gemini API quota

---

## 📄 License

MIT License - feel free to use this project!

---

## ✅ Deployment Checklist

- [ ] `.env` file configured with production credentials
- [ ] Docker images built and tested
- [ ] All 4 services healthy
- [ ] Sample CSV processed successfully
- [ ] API responses validated
- [ ] Database backups configured
- [ ] Monitoring/logging enabled
- [ ] Security review completed

---

**Built with ❤️ for the Alemeno Backend + DevOps Internship**