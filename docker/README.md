# Docker & Docker Compose Deployment Guide

This directory details the containerization architecture, multi-stage Dockerfiles, and orchestration workflows for the **AI-Powered E-KYC Identity Verification Platform**.

---

## 1. Container Architecture Overview

The platform uses a production-hardened microservices architecture orchestrated via Docker Compose:

```mermaid
flowchart TD
    subgraph Host["Host Machine / Ingress"]
        Browser["User Browser / Client"]
        DevHost["Developer Host Machine"]
    end

    subgraph DockerCompose["Docker Compose (ekyc-network)"]
        subgraph IngressLayer["Edge & Ingress (Port 80)"]
            Frontend["frontend (Nginx 1.27 Alpine)\n- Multi-stage build\n- Reverse proxy /api/ -> backend:8000\n- Reverse proxy /docs -> backend:8000\n- Healthcheck: /healthz"]
        end

        subgraph AppLayer["Application Layer (Internal Port 8000)"]
            Backend["backend (Python 3.11-slim FastAPI)\n- Non-root user: appuser (UID 10001)\n- Local EasyOCR & DeepFace FaceNet\n- Healthcheck: /api/v1/health\n- Uvicorn 2 workers"]
        end

        subgraph DBLayer["Data Layer (Port 5432)"]
            DB["db (PostgreSQL 15 Alpine)\n- Persistent storage\n- Healthcheck: pg_isready\n- Exposed to host for dev"]
            Migrate["migrate (Alembic One-Shot)\n- Runs 'alembic upgrade head'\n- Exits with 0 after completion"]
        end

        subgraph NamedVolumes["Named Persistent Docker Volumes"]
            VolDB[("ekyc-db-data\nPostgreSQL Relational DB")]
            VolAI[("ekyc-ai-models-cache\nEasyOCR Model Weights")]
            VolDF[("ekyc-deepface-models-cache\nDeepFace FaceNet Weights")]
            VolLogs[("ekyc-backend-logs\nRotating App Logs")]
        end
    end

    Browser -->|HTTP Port 80| Frontend
    DevHost -.->|127.0.0.1:5432 Local Dev| DB
    Frontend -->|Internal HTTP Proxy| Backend
    Migrate -->|DDL Migration on boot| DB
    Backend -->|SQLAlchemy Connection Pool| DB
    DB --- VolDB
    Backend --- VolAI & VolDF & VolLogs
```

---

## 2. Service Specifications

| Service | Image / Base | Internal Port | Host Port | Health Check | Description |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`db`** | `postgres:15-alpine` | `5432` | `127.0.0.1:5432` | `pg_isready -U postgres -d ekyc_db` | Relational identity store bound to localhost only with persistent storage volume. |
| **`migrate`** | `ekyc-backend:latest` | N/A (CLI) | N/A | Exits `0` on success | One-shot Alembic migration container sharing the backend image. Runs `alembic upgrade head`. |
| **`backend`** | `ekyc-backend:latest` | `8000` | N/A (Internal) | `curl -f http://127.0.0.1:8000/api/v1/health` | Multi-stage FastAPI ASGI engine, local EasyOCR, OpenCV, and DeepFace FaceNet. Runs under unprivileged UID 10001. |
| **`frontend`** | `ekyc-frontend:latest` | `80` | `80` (or `${FRONTEND_PORT}`) | `wget --spider http://127.0.0.1:80/healthz` | Multi-stage React 18 production bundle served via Nginx reverse proxy. |

---

## 3. Multi-Stage Dockerfiles Deep Dive

### A. Backend Container (`Dockerfile.backend`)
- **Stage 1 (`builder`):** `python:3.11-slim` installs `gcc`, `libpq-dev`, CPU-only `torch`/`torchvision` (`--index-url https://download.pytorch.org/whl/cpu` to avoid multi-GB CUDA libraries), and Python dependencies into `/opt/venv` with `--no-cache-dir --no-compile`.
- **Stage 2 (`runtime`):** Fresh `python:3.11-slim` copies only `/opt/venv` and runtime shared libraries (`libgl1`, `libglib2.0-0`, `libgomp1`, `libpq5`, `curl`)—leaving compilers and build headers out of the production image.
- **Security:** Creates dedicated unprivileged non-root user `appuser:appgroup` (`UID 10001`), runs with `no-new-privileges:true`, and enables `--proxy-headers` for Nginx IP forwarding.
- **AI Models & Ephemeral Storage:** Copies `data/` (`haarcascade_frontalface_default.xml` plus optional local `.deepface` weights) and persists EasyOCR/FaceNet model caches across restarts via named volumes, while mounting `/app/data/temp_faces` as `64 MB` in-memory `tmpfs`.

### B. Frontend Container (`Dockerfile.frontend`)
- **Stage 1 (Builder):** `node:20-alpine` installs dependencies via `npm ci` and runs `npm run build` with TypeScript static compilation.
- **Stage 2 (Production Server):** `nginx:1.27-alpine-slim` receives the compiled `/app/dist` static files and custom `nginx.conf`.
- **Reverse Proxy Routing:**
  - `location /`: Serves React SPA static assets with cache-busting headers and SPA HTML5 fallback (`try_files $uri $uri/ /index.html`).
  - `location /api/`: Proxies requests directly to `http://backend:8000` with 180-second timeout for computer vision inference.
  - `location ~* ^/(docs|redoc|openapi\.json|health)`: Proxies Swagger documentation and health checks directly to the backend.
  - `location /healthz`: Dedicated lightweight Nginx health probe returning HTTP 200.

---

## 4. Quickstart Commands

### 1. Launch the Complete Stack
From the project root:

```bash
docker compose up --build -d
```

### 2. Verify Container Health
```bash
docker compose ps
```
All containers should display `Up (healthy)`.

### 3. View Real-Time Logs
```bash
# Follow backend logs (including AI model loading and inference)
docker compose logs -f backend

# Follow migration runner logs
docker compose logs migrate

# Follow Nginx proxy access logs
docker compose logs -f frontend
```

### 4. Hybrid Development Mode (DB Only)
If you wish to develop locally with Python and Node while running PostgreSQL inside Docker:

```bash
# Start only the database container
docker compose up -d db

# Verify port 5432 is accessible from localhost
docker compose ps db
```

Now you can run `python run_backend.py` and `npm run dev` in `frontend-react/` on your host machine.

### 5. Execute Database Migrations Manually
```bash
docker compose run --rm migrate alembic upgrade head
```

### 6. Stop and Clean Up
```bash
# Stop containers gracefully
docker compose down

# Stop containers and remove persistent volumes (WARNING: Deletes database data)
docker compose down -v
```

---

## 5. Persistent Named Volumes & Ephemeral Storage

| Volume / Mount | Target Container Path | Purpose |
| :--- | :--- | :--- |
| **`ekyc-db-data`** | `/var/lib/postgresql/data` | Preserves PostgreSQL tables, records, users, and audit logs across container restarts. |
| **`ekyc-ai-models-cache`** | `/home/appuser/.EasyOCR` | Stores downloaded EasyOCR detector and recognition neural network weights. |
| **`ekyc-deepface-models-cache`** | `/app/data/.deepface` | Persists DeepFace FaceNet weights across container recreations. |
| **`ekyc-backend-logs`** | `/app/logs` | Stores rotating OCR logs (capped at 15 MB) alongside `json-file` container log rotation (`10m × 3`). |
| **`tmpfs` (64 MB RAM)** | `/app/data/temp_faces` | Ephemeral in-memory scratch space for cropped document portraits (never hits container overlay disk). |

---

## 6. Production Hardening & Resource Allocation

`docker-compose.yml` configures production safeguards directly:
- **PostgreSQL Host Binding:** `127.0.0.1:5432` prevents direct internet exposure of the database port.
- **Privilege Restrictions:** `security_opt: [no-new-privileges:true]` on every service and non-root execution (`UID 10001`) in `backend`.
- **Resource Limits:** `backend` capped at `2.0` CPUs / `3072M` RAM, `db` at `1.0` CPU / `512M` RAM, and `frontend` at `0.5` CPU / `128M` RAM.

