"""PlacementSync FastAPI application."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.openapi.docs import get_swagger_ui_html, get_redoc_html
from fastapi.openapi.utils import get_openapi
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_db  # noqa: F401  (ensured importable)
from app.api.routes import (
    analytics,
    audit,
    auth,
    backup,
    bulk_import,
    communication,
    drive,
    emails,
    email_send,
    excel,
    extraction,
    gmail,
    notifications,
    policy,
    public,
    records,
    reports,
    scheduler,
    student_portal,
    students,
    tracking,
    verification,
)
from app.core.config import settings, validate_settings
from app.core.database import get_engine
from app.core.logging import logger


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Application startup and shutdown.

    Startup fails fast on bad configuration and then brings up the background
    email-polling scheduler. Shutdown always stops the scheduler so a reload
    does not leave a stray thread behind.
    """
    from app.core.migrations import prepare_database
    from app.services.scheduler_service.service import start_scheduler, stop_scheduler

    validate_settings()
    prepare_database()
    logger.info("PlacementSync started. Database: %s", settings.database_url)
    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()
        logger.info("PlacementSync shutting down")


app = FastAPI(
    title="PlacementSync",
    lifespan=lifespan,
    description="""
    # PlacementSync — Intelligent Placement Information Management System

    Automate placement record entry from college placement coordinator emails
    with human verification, Excel register, and analytics dashboard.

    ## Features

    * **Email Processing**: Upload `.eml` files or connect via Gmail OAuth 2.0
    * **Classification**: Automatic email classification (selection, shortlisting, interview, offer letter, general, unrelated)
    * **Extraction**: Rule-based extraction of company, student names, roles, CTC, branches, registration numbers
    * **Attachments**: PDF and DOCX attachment text extraction
    * **Human Verification**: Review and approve/reject extraction results before recording
    * **Database**: SQLite (dev) / PostgreSQL (production) with normalized schema
    * **Excel**: Append-only placement register with duplicate avoidance
    * **Dashboard**: Recharts-powered analytics with branch, company, and package statistics
    * **Audit Logs**: Complete change history for all placement records
    * **Backup & Recovery**: Database and Excel backup/restore
    * **Authentication**: JWT-based auth with role-based access control (admin, placement_officer, viewer)
    * **Automation**: Scheduled email polling via APScheduler
    * **Bulk Operations**: Approve/reject multiple extraction results at once
    * **Student Roster**: CSV/XLSX import with dry-run preview, master data and placement history
    * **Institution Reports**: NAAC/NIRF-style cohort report, PDF export and public aggregate stats
    * **Tamper-evident Audit**: SHA-256 hash chain over every audit entry with `/api/audit/verify`
    * **Offer Lifecycle**: one-offer / dream-offer policy, student accept/decline, offer analytics
    * **Persistent Notifications**: durable staff/student inbox with read state and live WebSocket refresh
    * **Deadline Reminders**: daily deduplicated offer and drive-registration reminders
    * **Register Corrections**: officer-only in-place fixes with audit trail and student notice
    * **Drive Lifecycle**: validated status/job type, edit controls, student withdrawal and re-apply
    * **Inbox Controls**: category/unread filters, mark-unread, clear-read and load-more

    ## Authentication

    Most endpoints require JWT authentication. Obtain a token via `/api/auth/login`
    and include it in the `Authorization: Bearer <token>` header.

    ## Rate Limits

    None currently configured. Contact administrator for production rate limits.

    ## Support

    Open an issue on GitHub for bugs or feature requests.
    """,
    version="1.0.0-phase27",
    contact={
        "name": "PlacementSync Support",
        "url": "https://github.com/JosephJonathanFernandes/placementsync-mis/issues",
    },
    license_info={
        "name": "Internal Use",
        "url": "https://github.com/JosephJonathanFernandes/placementsync-mis",
    },
    servers=[
        {"url": "http://localhost:8000", "description": "Development server"},
        {"url": "https://api.placementsync.example.com", "description": "Production server"},
    ],
    openapi_tags=[
        {"name": "health", "description": "Health check endpoint"},
        {"name": "auth", "description": "Authentication: login, register, user management, Gmail OAuth"},
        {"name": "emails", "description": "Email upload and management"},
        {"name": "extraction", "description": "Information extraction and human review workflow"},
        {"name": "records", "description": "Placement records and dashboard statistics"},
        {"name": "policy", "description": "One-offer and dream-offer placement policy"},
        {"name": "excel", "description": "Excel placement register export"},
        {"name": "gmail", "description": "Gmail OAuth and email fetching"},
        {"name": "scheduler", "description": "Automatic email polling scheduler"},
        {"name": "audit", "description": "Audit log entries and hash-chain integrity verification"},
        {"name": "backup", "description": "Database and Excel backup/restore"},
        {"name": "students", "description": "Student roster import, master data and placement history"},
        {"name": "analytics", "description": "Placement analytics and institution-wide reports"},
        {"name": "reports", "description": "PDF reports including the institution report pack"},
        {"name": "public", "description": "Unauthenticated aggregate placement statistics"},
        {"name": "notifications", "description": "Durable staff/student inbox, read state and deadline reminders"},
    ],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["*"],
)

app.include_router(audit.router)
app.include_router(auth.router)
app.include_router(backup.router)
app.include_router(emails.router)
app.include_router(extraction.router)
app.include_router(records.router)
app.include_router(policy.router)
app.include_router(excel.router)
app.include_router(gmail.router)
app.include_router(scheduler.router)
app.include_router(notifications.router)
app.include_router(reports.router)
app.include_router(student_portal.router)
app.include_router(drive.router)
app.include_router(communication.router)
app.include_router(tracking.router)
app.include_router(bulk_import.router)
app.include_router(email_send.router)
app.include_router(analytics.router)
app.include_router(verification.router)
app.include_router(students.router)
app.include_router(public.router)


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
    """Handle database errors gracefully."""
    logger.exception("Database error on %s %s: %s", request.method, request.url, exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Database error. Please try again later."},
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected errors gracefully."""
    logger.exception("Unexpected error on %s %s: %s", request.method, request.url, exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected error occurred."},
    )


@app.get("/health", tags=["health"])
def health(db: Session = Depends(get_db)):
    """Health check with database connectivity verification."""
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        logger.exception("Database health check failed")

    status_code = 200 if db_ok else 503
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "ok" if db_ok else "degraded",
            "app": settings.app_name,
            "env": settings.app_env,
            "database": "connected" if db_ok else "disconnected",
        },
    )


@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html():
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="PlacementSync API Documentation",
        swagger_ui_parameters={"deepLinking": True, "displayRequestDuration": True},
    )


@app.get("/redoc", include_in_schema=False)
async def custom_redoc_html():
    return get_redoc_html(
        openapi_url="/openapi.json",
        title="PlacementSync API Documentation",
    )


def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    openapi_schema = get_openapi(
        title="PlacementSync",
        version="1.0.0-phase27",
        description=app.description,
        routes=app.routes,
        servers=app.servers,
    )
    openapi_schema["info"]["x-logo"] = {
        "url": "https://github.com/JosephJonathanFernandes/placementsync-mis/raw/main/docs/logo.png",
        "altText": "PlacementSync Logo",
    }
    openapi_schema["components"]["securitySchemes"] = {
        "BearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "Enter your JWT access token obtained from /api/auth/login",
        }
    }
    # Apply bearer auth to all endpoints except health, auth, and docs
    for path, methods in openapi_schema["paths"].items():
        if not path.startswith(("/api/auth", "/api/public")) and path not in ["/health", "/docs", "/redoc", "/openapi.json"]:
            for method in methods:
                if methods[method].get("security") is None:
                    methods[method]["security"] = [{"BearerAuth": []}]
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi
