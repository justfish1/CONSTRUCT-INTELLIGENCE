"""HTTP API for the independently testable construction intelligence core."""
from datetime import date
import json
import hashlib
from decimal import Decimal
from fastapi import FastAPI, HTTPException, Body, Depends, Query, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import os
from pydantic import BaseModel, ConfigDict, Field
from .evm import CostPosition, EarnedValuePosition, Milestone, weighted_progress
from .portfolio import aggregate_cost_positions
from .import_export import import_cost_csv, export_cost_csv
from .baselines import BaselineStore
from .operational_store import OperationalStore

app = FastAPI(title="CONSTRUCT INTELLIGENCE Core API", version="0.13.0-rebuild")
security = HTTPBearer(auto_error=False)

@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'")
    if request.url.path.startswith("/v1/"):
        response.headers.setdefault("Cache-Control", "no-store")
    if request.url.scheme == "https":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response

class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

class CostRequest(StrictModel):
    currency: str = Field(min_length=3, max_length=3)
    approved_budget: Decimal
    actual_cost: Decimal
    committed_cost: Decimal

class EVMRequest(StrictModel):
    planned_value: Decimal
    earned_value: Decimal
    actual_cost: Decimal

class MilestoneInput(StrictModel):
    name: str
    planned_weight: Decimal
    planned_date: date
    actual_date: date | None = None

class ProgressRequest(StrictModel):
    as_of: date
    milestones: list[MilestoneInput] = Field(min_length=1)

@app.get('/health')
def health():
    return {"status": "ok", "version": app.version, "scope": "construction-portfolio-prototype"}

@app.post('/v1/cost-position')
def cost_position(req: CostRequest):
    try:
        p = CostPosition.build(req.currency, req.approved_budget, req.actual_cost, req.committed_cost)
    except (ValueError, ArithmeticError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"currency": p.currency, "approved_budget": str(p.approved_budget),
            "actual_cost": str(p.actual_cost), "committed_cost": str(p.committed_cost),
            "remaining_budget": str(p.remaining_budget),
            "committed_over_budget": p.committed_over_budget,
            "budget_variance_vs_proxy": str(p.budget_variance_vs_proxy),
            "forecast_at_completion_proxy": str(p.forecast_at_completion_proxy),
            "proxy_warning": "Exposure proxy only; not a true EAC forecast."}

@app.post('/v1/earned-value')
def earned_value(req: EVMRequest):
    try:
        return EarnedValuePosition.build(req.planned_value, req.earned_value, req.actual_cost).as_dict()
    except (ValueError, ArithmeticError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post('/v1/milestone-progress')
def milestone_progress(req: ProgressRequest):
    try:
        items = [Milestone.build(m.name, m.planned_weight, m.planned_date.isoformat(),
                                 m.actual_date.isoformat() if m.actual_date else None) for m in req.milestones]
        return weighted_progress(items, req.as_of.isoformat())
    except (ValueError, ArithmeticError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post('/v1/portfolio/cost-summary')
def portfolio_summary(requests: list[CostRequest] = Body(...)):
    try:
        positions = [CostPosition.build(r.currency, r.approved_budget, r.actual_cost, r.committed_cost) for r in requests]
        return {"currencies": aggregate_cost_positions(positions),
                "note": "Totals are grouped by currency; no cross-currency conversion is performed."}
    except (ValueError, ArithmeticError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

# Import/export and baseline endpoints are deliberately separate from live ERP writes.
baseline_store = BaselineStore(os.environ.get("CI_BASELINE_DB", "construct_intelligence_baselines.sqlite3"))
_mfa_keyring_raw = os.getenv("CONSTRUCT_MFA_KEYRING", "")
try:
    _mfa_keyring_json = json.loads(_mfa_keyring_raw) if _mfa_keyring_raw else {}
    _mfa_keys = {k: __import__("base64").urlsafe_b64decode(v + "=" * (-len(v) % 4)) for k, v in _mfa_keyring_json.items()}
except Exception as exc:
    raise RuntimeError("Invalid CONSTRUCT_MFA_KEYRING configuration") from exc
operational_store = OperationalStore(os.environ.get("CI_OPERATIONAL_DB", "construct_intelligence_operational.sqlite3"), encryption_keys=_mfa_keys, active_key_id=os.getenv("CONSTRUCT_MFA_ACTIVE_KEY_ID", "primary"))

def require_token(credentials: HTTPAuthorizationCredentials | None = Depends(security)) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Bearer authentication required", headers={"WWW-Authenticate": "Bearer"})
    return credentials.credentials

def require_org_access(token: str, organization_id: str, roles: tuple[str, ...] = ()):
    try:
        return operational_store.authorize(token, organization_id, roles)
    except PermissionError as exc:
        if str(exc) == "Authentication or organization access required":
            raise HTTPException(status_code=404, detail="Organization not found") from exc
        raise HTTPException(status_code=403, detail=str(exc)) from exc

def require_project_access(token: str, project_id: str, roles: tuple[str, ...] = ()):
    try:
        return operational_store.authorize_project(token, project_id, roles)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    except PermissionError as exc:
        if str(exc) == "Authentication or organization access required":
            raise HTTPException(status_code=404, detail="Project not found") from exc
        raise HTTPException(status_code=403, detail=str(exc)) from exc


class BaselineRequest(StrictModel):
    project_id: str = Field(min_length=1, max_length=128)
    payload: dict

class CSVImportRequest(StrictModel):
    csv_text: str
    mapping: dict[str, str] | None = None

@app.post('/v1/import/cost-csv')
def import_csv_endpoint(req: CSVImportRequest):
    try:
        rows = import_cost_csv(req.csv_text, req.mapping)
        return {"rows_imported": len(rows), "rows": [{k: str(v) if isinstance(v, Decimal) else v for k, v in r.items()} for r in rows],
                "mode": "preview_only", "warning": "No project database is modified by this endpoint."}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post('/v1/organizations/{organization_id}/imports/cost-csv')
def create_cost_import_batch(organization_id: str, req: CSVImportRequest, token: str = Depends(require_token)):
    membership = require_org_access(token, organization_id, ("owner", "admin", "project_manager", "analyst"))
    try:
        rows = import_cost_csv(req.csv_text, req.mapping)
        digest = hashlib.sha256(req.csv_text.encode("utf-8")).hexdigest()
        batch = operational_store.create_import_batch(organization_id, membership["user_id"], rows, digest)
        return {**batch, "mode": "approval_required", "warning": "Preview only. No cost ledger entries are written until an authorized approver approves this batch."}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        status = 409 if "already been submitted" in str(exc) else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc

@app.get('/v1/organizations/{organization_id}/imports/{batch_id}')
def get_cost_import_batch(organization_id: str, batch_id: str, token: str = Depends(require_token)):
    require_org_access(token, organization_id)
    try:
        return operational_store.import_batch(organization_id, batch_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Import batch not found") from exc

@app.post('/v1/organizations/{organization_id}/imports/{batch_id}/approve')
def approve_cost_import_batch(organization_id: str, batch_id: str, token: str = Depends(require_token)):
    membership = require_org_access(token, organization_id, ("owner", "admin", "project_manager"))
    try:
        return operational_store.approve_import_batch(organization_id, batch_id, membership["user_id"])
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Import batch not found") from exc
    except ValueError as exc:
        status = 409 if "already been approved" in str(exc) else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc

@app.post('/v1/export/cost-csv')
def export_csv_endpoint(rows: list[dict] = Body(min_length=0)):
    try:
        return {"csv": export_cost_csv(rows), "mode": "generated_text"}
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post('/v1/projects/{project_id}/baselines')
def create_baseline(project_id: str, req: BaselineRequest, token: str = Depends(require_token)):
    if req.project_id != project_id:
        raise HTTPException(status_code=422, detail="Path project_id and body project_id must match")
    membership = require_project_access(token, project_id, ("owner", "admin", "project_manager"))
    try:
        return baseline_store.create_revision(membership["organization_id"], project_id, req.payload)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.get('/v1/projects/{project_id}/baselines')
def baseline_history(project_id: str, token: str = Depends(require_token)):
    membership = require_project_access(token, project_id)
    return {"project_id": project_id, "revisions": baseline_store.history(membership["organization_id"], project_id)}


class OrganizationRequest(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    owner_email: str = Field(min_length=3, max_length=254)
    owner_password: str = Field(min_length=12, max_length=256)

class LoginRequest(StrictModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)

class MFAChallengeRequest(StrictModel):
    challenge_token: str = Field(min_length=20, max_length=256)
    code: str = Field(min_length=6, max_length=32)

class MFAConfirmRequest(StrictModel):
    code: str = Field(min_length=6, max_length=6)

class MFARecoveryResetRequest(StrictModel):
    password: str = Field(min_length=1, max_length=256)
    recovery_code: str = Field(min_length=8, max_length=64)

class PasswordChangeRequest(StrictModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=12, max_length=256)

class MemberCreateRequest(StrictModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=256)
    role: str

class ProjectCreateRequest(StrictModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    currency: str = Field(min_length=3, max_length=3)
    approved_budget: Decimal

class CostEntryRequest(StrictModel):
    entry_type: str
    amount: Decimal
    reference: str = Field(default="", max_length=200)
    occurred_on: date | None = None

class ScheduleMilestoneRequest(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    weight_pct: Decimal = Field(gt=0, le=100, decimal_places=2)
    planned_date: date

class CompleteMilestoneRequest(StrictModel):
    actual_date: date

@app.post('/v1/organizations')
def create_organization(req: OrganizationRequest):
    """Create an organization and its first owner atomically."""
    try:
        return operational_store.create_owner_and_organization(req.name, req.owner_email, req.owner_password)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post('/v1/auth/login')
def login(req: LoginRequest, request: Request):
    client_ip = request.client.host if request.client else "unknown"
    try:
        return operational_store.login(req.email, req.password, client_ip)
    except PermissionError as exc:
        if str(exc) == "Login temporarily rate limited":
            raise HTTPException(status_code=429, detail="Too many failed login attempts. Try again in 15 minutes.",
                                headers={"Retry-After": "900"}) from exc
        raise HTTPException(status_code=401, detail="Invalid email or password", headers={"WWW-Authenticate": "Bearer"}) from exc

@app.post('/v1/auth/mfa/challenge')
def verify_mfa_challenge(req: MFAChallengeRequest):
    try:
        return operational_store.verify_mfa_challenge(req.challenge_token, req.code)
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

@app.post('/v1/auth/mfa/enroll')
def begin_mfa_enrollment(token: str = Depends(require_token)):
    try:
        return operational_store.begin_mfa_enrollment(token)
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

@app.post('/v1/auth/mfa/confirm')
def confirm_mfa_enrollment(req: MFAConfirmRequest, token: str = Depends(require_token)):
    try:
        return operational_store.confirm_mfa_enrollment(token, req.code)
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.get('/v1/auth/sessions')
def list_auth_sessions(token: str = Depends(require_token)):
    try:
        return {"sessions": operational_store.list_sessions(token)}
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

@app.delete('/v1/auth/sessions/{session_id}')
def revoke_auth_session(session_id: str, token: str = Depends(require_token)):
    try:
        operational_store.revoke_session(token, session_id)
        return {"status": "session_revoked"}
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

@app.post('/v1/auth/mfa/reset-with-recovery')
def reset_mfa_with_recovery(req: MFARecoveryResetRequest, token: str = Depends(require_token)):
    try:
        revoked = operational_store.reset_mfa_with_recovery(token, req.password, req.recovery_code)
        return {"status": "mfa_disabled", "other_sessions_revoked": revoked,
                "next_step": "Re-enroll MFA from an authenticated session and store the new recovery codes securely."}
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

@app.post('/v1/auth/change-password')
def change_auth_password(req: PasswordChangeRequest, token: str = Depends(require_token)):
    try:
        revoked = operational_store.change_password(token, req.current_password, req.new_password)
        return {"status": "password_changed", "other_sessions_revoked": revoked}
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post('/v1/auth/logout')
def logout(token: str = Depends(require_token)):
    operational_store.logout(token)
    return {"status": "logged_out"}

@app.post('/v1/auth/logout-other-sessions')
def logout_other_sessions(token: str = Depends(require_token)):
    try:
        revoked = operational_store.logout_other_sessions(token)
        return {"status": "other_sessions_revoked", "revoked_count": revoked}
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

@app.post('/v1/organizations/{organization_id}/members')
def add_member(organization_id: str, req: MemberCreateRequest, token: str = Depends(require_token)):
    require_org_access(token, organization_id, ("owner", "admin"))
    try:
        return operational_store.add_member(organization_id, req.email, req.password, req.role)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.get('/v1/organizations/{organization_id}/portfolio-summary')
def organization_portfolio_summary(organization_id: str, token: str = Depends(require_token)):
    require_org_access(token, organization_id)
    return operational_store.portfolio_summary(organization_id)

@app.get('/v1/organizations/{organization_id}/portfolio-schedule-summary')
def organization_portfolio_schedule_summary(organization_id: str, as_of: date = Query(...),
                                            token: str = Depends(require_token)):
    require_org_access(token, organization_id)
    try:
        return operational_store.portfolio_schedule_summary(organization_id, as_of.isoformat())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post('/v1/organizations/{organization_id}/projects')
def create_project(organization_id: str, req: ProjectCreateRequest, token: str = Depends(require_token)):
    require_org_access(token, organization_id, ("owner", "admin", "project_manager"))
    try:
        return operational_store.create_project(organization_id, req.code, req.name, req.currency, req.approved_budget)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValueError, ArithmeticError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post('/v1/projects/{project_id}/cost-entries')
def add_cost_entry(project_id: str, req: CostEntryRequest, token: str = Depends(require_token)):
    require_project_access(token, project_id, ("owner", "admin", "project_manager"))
    try:
        return operational_store.add_cost_entry(project_id, req.entry_type, req.amount, req.reference,
                                                req.occurred_on.isoformat() if req.occurred_on else None)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValueError, ArithmeticError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.get('/v1/projects/{project_id}/operational-summary')
def operational_summary(project_id: str, token: str = Depends(require_token)):
    require_project_access(token, project_id)
    try:
        return operational_store.project_summary(project_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

@app.get('/v1/projects/{project_id}/audit-history')
def operational_audit_history(project_id: str, token: str = Depends(require_token)):
    require_project_access(token, project_id)
    return {"project_id": project_id, "events": operational_store.audit_history(project_id)}

@app.post('/v1/projects/{project_id}/schedule/milestones')
def create_schedule_milestone(project_id: str, req: ScheduleMilestoneRequest, token: str = Depends(require_token)):
    require_project_access(token, project_id, ("owner", "admin", "project_manager"))
    try:
        return operational_store.create_milestone(project_id, req.name, req.weight_pct, req.planned_date.isoformat())
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post('/v1/projects/{project_id}/schedule/milestones/{milestone_id}/complete')
def complete_schedule_milestone(project_id: str, milestone_id: str, req: CompleteMilestoneRequest,
                               token: str = Depends(require_token)):
    require_project_access(token, project_id, ("owner", "admin", "project_manager"))
    try:
        return operational_store.complete_milestone(project_id, milestone_id, req.actual_date.isoformat())
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.get('/v1/projects/{project_id}/schedule-summary')
def schedule_summary(project_id: str, as_of: date = Query(...), token: str = Depends(require_token)):
    require_project_access(token, project_id)
    try:
        return operational_store.schedule_summary(project_id, as_of.isoformat())
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

# Lightweight first-party web client. Static assets contain no third-party scripts.
from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

_WEB_DIR = Path(__file__).resolve().parent.parent / "web"
if _WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(_WEB_DIR), html=True), name="web")
