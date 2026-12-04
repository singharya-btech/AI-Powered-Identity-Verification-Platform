# FastAPI AI Backend Engine Guide

This directory contains the Python FastAPI backend engine for the **AI-Powered E-KYC Identity Verification Platform**.

---

## 1. Backend Architecture

```mermaid
flowchart TD
    Client["Client / API Gateway"] -->|HTTP / REST| Router["FastAPI Router (/api/v1)"]
    
    subgraph CoreServices["Application Services (backend/app/services)"]
        OCR["DocumentOcrService\n- OpenCV preprocessing\n- EasyOCR engine\n- Structured regex parser"]
        Face["FaceVerificationService\n- Haar Cascade face detection\n- DeepFace FaceNet 128D embeddings\n- Cosine distance matching"]
        Workflow["KycWorkflowService\n- State machine transitions\n- Role validation & audit logging"]
        Report["KycReportService\n- CSV & Excel streaming\n- Formula injection defense"]
    end

    subgraph SecurityCore["Core Security & Middleware"]
        Auth["JWT & Bcrypt Security\n- HS256 algorithm\n- RBAC: ADMIN & CUSTOMER"]
        Metrics["Prometheus Middleware\n- Zero-PII metric instrumentation"]
    end

    subgraph DataStorage["Persistence Layer (PostgreSQL)"]
        ORM["SQLAlchemy 2.x Models\n- User, Role, KycSession, AuditLog"]
        Migrations["Alembic Migrations\n- Versions 0001 to 0005"]
    end

    Router --> Auth
    Router --> Metrics
    Router --> OCR
    Router --> Face
    Router --> Workflow
    Router --> Report
    Workflow --> ORM
    ORM --> Migrations
```

---

## 2. Directory Structure

```
backend/
├── app/
│   ├── api/
│   │   ├── v1/
│   │   │   ├── auth.py            # Registration, login, profile, admin user management
│   │   │   ├── health.py          # Detailed runtime and database health endpoint
│   │   │   ├── kyc.py             # OCR upload, face verification, admin review, export
│   │   │   └── router.py          # API v1 route aggregator
│   │   └── deps.py                # Reusable auth dependencies (get_current_user, require_admin)
│   ├── core/
│   │   ├── config.py              # Pydantic Settings (.env configuration validation)
│   │   ├── metrics.py             # Prometheus metrics collectors & middleware
│   │   └── security.py            # Bcrypt hashing, JWT generation, password validation
│   ├── db/
│   │   ├── base.py                # SQLAlchemy DeclarativeBase
│   │   └── session.py             # Engine creation, connection pooling, check_db_connection
│   ├── models/                    # SQLAlchemy database models
│   │   ├── audit_log.py           # Regulatory immutable audit logs
│   │   ├── kyc_session.py         # Verification sessions with OCR and biometric status
│   │   ├── role.py                # Role definitions (ADMIN, CUSTOMER)
│   │   └── user.py                # User credentials, active state, verification status
│   ├── schemas/                   # Pydantic request/response validation schemas
│   └── services/                  # Business logic services
│       ├── face_service.py        # FaceNet biometric comparison service
│       ├── ocr_service.py         # Document OCR extraction service
│       ├── report_service.py      # CSV and Excel export with CWE-1236 sanitization
│       └── workflow_service.py    # State machine engine for KYC applications
├── migrations/                    # Alembic schema migration versions (0001 - 0005)
├── scripts/
│   ├── create_admin.py            # Administrator provisioning and synchronization script
│   └── init_models.py             # AI model cache verifier and pre-downloader
├── config.yaml                    # Computer vision configuration
└── requirements.txt               # Backend dependencies
```

---

## 3. Local Computer Vision & Biometric Pipeline

The platform runs **100% locally** without requiring cloud computer vision APIs or third-party inference keys:

### A. Document OCR Processing
1. **Preprocessing (OpenCV):**
   - Image validation (minimum resolution `100x100` px, maximum size 5 MB, JPG/PNG whitelist).
   - Grayscale conversion, `GaussianBlur`, adaptive mean thresholding, and largest-contour bounding crop.
2. **Text Recognition (EasyOCR):**
   - Uses PyTorch-based neural network models running locally on CPU.
3. **Structured Entity Extraction:**
   - **PAN Card:** Regex extraction matching `[A-Z]{5}[0-9]{4}[A-Z]{1}`.
   - **Aadhaar Card:** 12-digit formatted sequence extraction (`\d{4}[\s\-]?\d{4}[\s\-]?\d{4}`) with masking (storing only last 4 digits).
4. **Data Minimization:**
   - Raw document images and full document numbers are never written unmasked to permanent database storage.

### B. Biometric Facial Verification
1. **Face Detection:**
   - OpenCV Haar Cascade (`haarcascade_frontalface_default.xml`) extracts face crops (`>= 80px` side) from both the identity document and live webcam selfie.
2. **128-Dimensional Deep Embeddings:**
   - DeepFace with the **FaceNet** model generates 128D feature embeddings.
3. **Cosine Similarity Matching:**
   - Computes cosine distance $d = 1 - \frac{u \cdot v}{\|u\|_2 \|v\|_2}$.
   - If distance $d \le 0.40$, the faces are verified as a **MATCH** (similarity score $\ge 60\%$).
4. **Ephemeral Storage:**
   - Face crops in `data/temp_faces/` are strictly ephemeral and removed immediately after comparison (with a 1-hour stale-file sweep).

---

## 4. Database Schema & Migration History

Alembic manages the PostgreSQL schema:

```
0001_initial_schema               Creates 'roles' and 'users' tables
        │
0002_add_kyc_ocr_fields           Creates 'kyc_sessions' table with document fields
        │
0003_add_face_verification_fields Adds face match score, distance, and status columns
        │
0004_add_kyc_workflow_fields      Adds workflow status and creates 'audit_logs' table
        │
0005_add_performance_indexes     Adds btree indexes on session status, dates, and user_id
```

To run migrations:
```bash
alembic upgrade head
```

---

## 5. Security & RBAC Enforcement

- **JWT Tokens:** Signed using HS256 algorithm with strict expiration (default: 60 minutes).
- **Password Hashing:** Passwords hashed using Bcrypt with 12 salt rounds.
- **Admin Boot Provisioning:** On startup, the backend provisions the administrator specified in `.env` (`ADMIN_EMAIL`, `ADMIN_PASSWORD`) if missing; existing admin credentials are preserved unless `ADMIN_SYNC_ON_BOOT=true`.
- **CWE-1236 Defense:** Compliance exports neutralize spreadsheet formula injection attacks by escaping cells starting with `=`, `+`, `-`, or `@`.

---

## 6. Running Locally & Testing

### Launch Backend
```bash
# In virtual environment:
python run_backend.py

# Or via Uvicorn:
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Run Local Test Suite (If Tests Are Present Locally)
```bash
# Test directories are excluded from the public repository via .gitignore
pytest backend/tests/ -v
```

