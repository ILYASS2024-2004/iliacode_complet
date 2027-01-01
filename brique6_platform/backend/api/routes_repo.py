import json

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from ..config import ROOT, mode, unavailable
from ..orchestration import mocks
from ..rbac import allowed
from ..storage.audit import log
from ..storage.memory_manager import database, record, session
from .routes_memory import owner, resolve_request_role

router = APIRouter(prefix="/api/repo")
DEPOT = ROOT / "brique3_rag/depot_entreprise"
ACL_POLICY_PATH = ROOT / "brique3_rag/acl_policy.json"
ALL_ROLES = ["dev", "testeur", "stagiaire", "admin"]


@router.get("/acl")
def acl_matrix(user=Depends(owner)):
    """Expose B3 ACL policy as a normalized role x folder matrix for the frontend."""
    try:
        raw = json.loads(ACL_POLICY_PATH.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise unavailable("B3 ACL policy") from exc
    if not isinstance(raw, dict):
        raise unavailable("B3 ACL policy")

    matrix: dict[str, list[str]] = {}
    # Support both {folder: [roles]} (current B3 file) and {role: [folders]}.
    if any(str(k).endswith("/") for k in raw.keys()):
        for folder, role_list in raw.items():
            if isinstance(role_list, list):
                matrix[str(folder)] = [str(r) for r in role_list]
    else:
        for role_name, folder_list in raw.items():
            if isinstance(folder_list, list):
                for folder in folder_list:
                    matrix.setdefault(str(folder), []).append(str(role_name))

    folders = sorted(matrix.keys())
    return {
        "source": "brique3_rag/acl_policy.json",
        "roles": ALL_ROLES,
        "folders": folders,
        "matrix": matrix,
    }


def repository(role):
    if mode() == "sovereign":
        allowed("docs/rules.md", role, True)
        return [
            p.relative_to(DEPOT).as_posix()
            for p in DEPOT.rglob("*")
            if p.is_file() and p.resolve().is_relative_to(DEPOT) and not p.is_symlink()
        ]
    return list(mocks.FILES)


@router.get("/tree")
def tree(role: str, request: Request, user=Depends(owner)):
    role = resolve_request_role(request, role)
    return sorted(
        p for p in repository(role) if allowed(p, role, mode() == "sovereign")
    )


def authorize(path, role):
    if not allowed(path, role, mode() == "sovereign"):
        raise HTTPException(403, "Role cannot access this file")
    if path not in repository(role):
        raise HTTPException(404, "Unknown file")


@router.get("/pdf")
def pdf(path: str, session_id: str, role: str, request: Request, user=Depends(owner)):
    from fastapi.responses import FileResponse

    role = resolve_request_role(request, role)
    if mode() != "sovereign" or not path.lower().endswith(".pdf"):
        raise HTTPException(404, "Unknown PDF")
    authorize(path, role)
    with database() as db:
        session(db, user, role, session_id)
    log(user, role, "read", {"path": path})
    return FileResponse(DEPOT / path, media_type="application/pdf",
                        headers={"Cache-Control": "private, no-store",
                                 "X-Content-Type-Options": "nosniff"})


@router.get("/file")
def file(path: str, session_id: str, role: str, request: Request, user=Depends(owner)):
    role = resolve_request_role(request, role)
    authorize(path, role)
    with database() as db:
        row = session(db, user, role, session_id)
        edit = db.execute(
            "SELECT content FROM edits WHERE sid=? AND path=?", (session_id, path)
        ).fetchone()
    if mode() == "sovereign":
        from ..storage.audit import clean

        if path.lower().endswith(".pdf"):
            from brique3_rag.pdf_search import pages
            try:
                content = clean("\n".join(pages(DEPOT / path)))
            except Exception as exc:
                raise HTTPException(422, "PDF unavailable") from exc
        else:
            content = clean((DEPOT / path).read_text(encoding="utf-8"))
    else:
        content = (
            edit[0]
            if edit
            else mocks.FIXED
            if row["fixed"] and path == mocks.SOURCE
            else mocks.FILES[path]
        )
    log(user, role, "read", {"path": path})
    return {"path": path, "content": content}


class Review(BaseModel):
    confirmed: bool


@router.post("/apply")
def apply(body: Review, session_id: str, role: str, request: Request, user=Depends(owner)):
    role = resolve_request_role(request, role)
    if mode() != "mock" or not body.confirmed or role not in {"dev", "admin"}:
        raise HTTPException(403, "Confirmed developer review required in mock mode")
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        session(db, user, role, session_id)
        if db.execute(
            "SELECT 1 FROM edits WHERE sid=? AND path=?", (session_id, mocks.SOURCE)
        ).fetchone():
            raise HTTPException(
                409, "File has manual edits. Review the current source."
            )
        offered = db.execute(
            "SELECT 1 FROM turns WHERE sid=? AND json_type(result,'$.diff_propose')='object'",
            (session_id,),
        ).fetchone()
        if not offered:
            raise HTTPException(409, "Request a proposal first")
        db.execute("UPDATE sessions SET fixed=1 WHERE id=?", (session_id,))
        record(db, user, role, "apply", {"path": mocks.SOURCE})
    return {"applied": True}


@router.post("/pytest")
def pytest(session_id: str, role: str, request: Request, user=Depends(owner)):
    role = resolve_request_role(request, role)
    path = mocks.TEST
    authorize(path, role)
    with database() as db:
        row = session(db, user, role, session_id)
        edited = db.execute(
            "SELECT 1 FROM edits WHERE sid=? AND path IN (?,?)",
            (session_id, mocks.SOURCE, mocks.TEST),
        ).fetchone()
    if edited:
        return {
            "simulated": True,
            "passed": None,
            "output": "Fixture changed. No simulated result is available for custom code.",
        }
    log(user, role, "pytest", {"path": path})
    if mode() == "sovereign":
        try:
            from brique4_agent.outils import executer_outil
        except ImportError as e:
            raise unavailable("B4 pytest") from e
        res = executer_outil("lancer_tests", {"fichier_test": path}, role=role)
        return {
            **res,
            "simulated": False,
            "passed": bool(res.get("succes")) if res.get("statut") == "ok" else False,
            "output": str(res.get("resultat", "")),
        }
    return {
        "simulated": True,
        "passed": bool(row["fixed"]),
        "output": path
        + "::test_zero "
        + (
            "PASSED"
            if row["fixed"]
            else "FAILED — expected valid_amount(0) to return True"
        ),
    }


class FileEdit(BaseModel):
    path: str
    original: str = Field(max_length=64000)
    content: str = Field(max_length=64000)
    confirmed: bool


@router.post("/edit")
def edit_file(body: FileEdit, session_id: str, role: str, request: Request, user=Depends(owner)):
    role = resolve_request_role(request, role)
    if mode() != "mock" or role not in {"admin", "dev"} or not body.confirmed:
        raise HTTPException(403, "Confirmed mock workspace edit required")
    authorize(body.path, role)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = session(db, user, role, session_id)
        previous = db.execute(
            "SELECT content FROM edits WHERE sid=? AND path=?", (session_id, body.path)
        ).fetchone()
        baseline = (
            mocks.FIXED
            if row["fixed"] and body.path == mocks.SOURCE
            else mocks.FILES[body.path]
        )
        if (previous[0] if previous else baseline) != body.original:
            raise HTTPException(409, "File changed since opening")
        db.execute(
            "INSERT OR REPLACE INTO edits VALUES(?,?,?)",
            (session_id, body.path, body.content),
        )
        record(db, user, role, "edit", {"path": body.path})
    return {"saved": True}
