"""Focused API tests. Run from the project root:

    pip install -r requirements.txt pytest httpx
    python -m pytest tests/ -q

Uses a throwaway SQLite database and no Supabase configuration, which
also proves the API starts without storage secrets (storage endpoints
return 503 instead of crashing at import).
"""
import os
import tempfile

os.environ.setdefault("SECRET_KEY", "test-secret-key-at-least-32-characters-long")
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(
    tempfile.mkdtemp(prefix="vendorvault-test-"), "test.db"
)
# A wildcard origin must be filtered out by the CORS hardening.
os.environ["FRONTEND_ORIGINS"] = "*,https://example.netlify.app"
os.environ.pop("SUPABASE_URL", None)
os.environ.pop("SUPABASE_SECRET_KEY", None)

from fastapi.testclient import TestClient  # noqa: E402

from app import models  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import allowed_origins, app  # noqa: E402
from app.security import create_registration_status_token, hash_password  # noqa: E402

Base.metadata.create_all(bind=engine)
client = TestClient(app)

ADMIN = {"email": "admin@example.com", "password": "admin-password-1"}
CONTRACTOR = {"email": "contractor@example.com", "password": "contractor-password-1"}


def seed():
    db = SessionLocal()
    try:
        if db.query(models.User).count():
            return
        c1 = models.Contractor(name="Alpha Services", email=CONTRACTOR["email"],
                               phone="9999999999", service_type="Electrical")
        c2 = models.Contractor(name="Beta Works", email="beta@example.com",
                               phone="8888888888", service_type="Plumbing")
        db.add_all([c1, c2])
        db.flush()
        db.add_all([
            models.User(email=ADMIN["email"], hashed_password=hash_password(ADMIN["password"]),
                        role="admin", status="approved"),
            models.User(email=CONTRACTOR["email"],
                        hashed_password=hash_password(CONTRACTOR["password"]),
                        role="contractor", status="approved", contractor_id=c1.id),
            models.User(email="pending@example.com",
                        hashed_password=hash_password("pending-password-1"),
                        role="contractor", status="pending", contractor_id=c2.id),
        ])
        doc = models.Document(contractor_id=c1.id, document_name="Licence",
                              file_name="x.pdf", file_path="x.pdf",
                              upload_date=models.datetime.now().date())
        db.add(doc)
        db.flush()
        admin = db.query(models.User).filter_by(email=ADMIN["email"]).one()
        db.add(models.Notification(user_id=admin.id, document_id=doc.id,
                                   reminder_days=7, title="t", message="m"))
        db.commit()
    finally:
        db.close()


seed()


def login(creds):
    r = client.post("/login", json=creds)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_health_and_security_headers():
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["database"] == "ok"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"


def test_cors_wildcard_origin_is_rejected():
    assert "*" not in allowed_origins
    assert allowed_origins == ["https://example.netlify.app"]


def test_unauthenticated_and_wrong_role():
    assert client.get("/contractors").status_code == 401
    headers = login(CONTRACTOR)
    assert client.get("/contractors", headers=headers).status_code == 403


def test_contractor_cannot_access_other_contractors_documents():
    headers = login(CONTRACTOR)
    db = SessionLocal()
    other_id = db.query(models.Contractor).filter_by(name="Beta Works").one().id
    db.close()
    assert client.get(f"/contractors/{other_id}/documents",
                      headers=headers).status_code == 403
    # Own documents are visible, and /documents is scoped to own records.
    own = client.get("/documents", headers=headers)
    assert own.status_code == 200
    assert all(d["contractor_name"] == "Alpha Services" for d in own.json())


def test_login_errors_do_not_reveal_whether_email_exists():
    unknown = client.post("/login", json={"email": "nobody@example.com",
                                          "password": "whatever-123"})
    wrong_pw = client.post("/login", json={"email": ADMIN["email"],
                                           "password": "wrong-password"})
    assert unknown.status_code == wrong_pw.status_code == 401
    assert unknown.json()["detail"] == wrong_pw.json()["detail"]


def test_registration_status_via_header():
    db = SessionLocal()
    pending = db.query(models.User).filter_by(email="pending@example.com").one()
    token = create_registration_status_token(pending.id)
    db.close()
    r = client.get("/registration-status",
                   headers={"X-Registration-Status-Token": token})
    assert r.status_code == 200 and r.json()["status"] == "pending"
    assert client.get("/registration-status").status_code == 401


def test_upload_rejects_non_pdf_and_storage_unconfigured_is_503():
    headers = login(CONTRACTOR)
    db = SessionLocal()
    cid = db.query(models.Contractor).filter_by(name="Alpha Services").one().id
    db.close()
    bad = client.post(f"/contractors/{cid}/documents", headers=headers,
                      data={"document_name": "Fake"},
                      files={"file": ("fake.pdf", b"not a pdf", "application/pdf")})
    assert bad.status_code == 400
    # A minimal valid PDF passes validation, then storage (unconfigured
    # in tests) must produce a clean 503, not a crash.
    from pypdf import PdfWriter
    import io
    buf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    writer.write(buf)
    ok_pdf = client.post(f"/contractors/{cid}/documents", headers=headers,
                         data={"document_name": "Real"},
                         files={"file": ("real.pdf", buf.getvalue(), "application/pdf")})
    assert ok_pdf.status_code == 503, ok_pdf.text


def test_delete_document_with_notification_succeeds():
    headers = login(ADMIN)
    db = SessionLocal()
    doc_id = db.query(models.Document).first().id
    db.close()
    r = client.delete(f"/documents/{doc_id}", headers=headers)
    assert r.status_code == 200, r.text
    db = SessionLocal()
    assert db.query(models.Document).filter_by(id=doc_id).first() is None
    assert db.query(models.Notification).filter_by(document_id=doc_id).count() == 0
    db.close()


def test_gzip_compresses_large_json():
    db = SessionLocal()
    try:
        contractor = db.query(models.Contractor).filter_by(
            email=CONTRACTOR["email"]).one()
        db.add_all([
            models.Document(
                contractor_id=contractor.id,
                document_name=f"Bulk document number {i} with a long name",
                file_name=f"bulk-{i}.pdf", file_path=f"bulk-{i}.pdf",
                upload_date=models.datetime.now().date(),
            )
            for i in range(30)
        ])
        db.commit()
    finally:
        db.close()
    r = client.get("/documents", headers={
        **login(ADMIN), "Accept-Encoding": "gzip"})
    assert r.status_code == 200
    assert r.headers.get("content-encoding") == "gzip"
    assert int(r.headers["x-total-count"]) >= 30


def test_generate_reminders_is_targeted_and_idempotent():
    from datetime import timedelta

    from app.main import india_today

    db = SessionLocal()
    try:
        contractor = db.query(models.Contractor).filter_by(
            email=CONTRACTOR["email"]
        ).one()
        today = india_today()
        db.add_all([
            models.Document(
                contractor_id=contractor.id,
                document_name="Expiring in 7 days",
                file_name="a.pdf", file_path="a.pdf",
                upload_date=today,
                expiry_date=today + timedelta(days=7),
            ),
            models.Document(
                contractor_id=contractor.id,
                document_name="Expiring in 8 days (catch-up 15)",
                file_name="b.pdf", file_path="b.pdf",
                upload_date=today,
                expiry_date=today + timedelta(days=8),
            ),
        ])
        db.commit()
    finally:
        db.close()

    headers = login(ADMIN)
    first = client.post("/notifications/generate-reminders", headers=headers)
    assert first.status_code == 200, first.text
    # Admin + contractor get the 7-day reminder for the first doc
    # and a catch-up 15-day-stage reminder for the 8-day doc.
    assert first.json()["created_count"] == 4

    second = client.post("/notifications/generate-reminders", headers=headers)
    assert second.status_code == 200, second.text
    assert second.json()["created_count"] == 0


def test_registration_status_does_not_mint_access_token():
    r = client.post("/register", json={
        "name": "New Person", "email": "newperson@example.com",
        "password": "password123", "phone": "9876543210",
        "service_type": "Electrical",
    })
    assert r.status_code == 201, r.text
    token = r.json()["status_token"]
    db = SessionLocal()
    try:
        user = db.query(models.User).filter_by(
            email="newperson@example.com").one()
        user.status = "approved"
        db.commit()
    finally:
        db.close()
    status = client.get("/registration-status",
                        headers={"X-Registration-Status-Token": token})
    assert status.status_code == 200
    assert status.json() == {"status": "approved"}


def test_company_name_wrong_type_is_422_not_500():
    r = client.post("/register", json={
        "name": "Bad Type", "company_name": 123,
        "email": "badtype@example.com", "password": "password123",
        "phone": "9876543210", "service_type": "Electrical",
    })
    assert r.status_code == 422
    assert '"input"' not in r.text


def test_api_docs_disabled_by_default():
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_dashboard_stats_scope_and_no_expiry_bucket():
    # Seed: c1 approved with a no-expiry doc; c2 pending, no docs.
    # Add a doc for the pending contractor: it must not inflate
    # admin document counts before approval.
    db = SessionLocal()
    try:
        pending = db.query(models.User).filter_by(
            email="pending@example.com").one()
        if not db.query(models.Document).filter_by(
                document_name="Pending Doc").first():
            db.add(models.Document(
                contractor_id=pending.contractor_id,
                document_name="Pending Doc", file_name="p.pdf",
                file_path="p.pdf",
                upload_date=models.datetime.now().date()))
            db.commit()
    finally:
        db.close()
    headers = login(ADMIN)
    stats = client.get("/dashboard/stats", headers=headers).json()
    buckets = (stats["expired_documents"] + stats["expiring_soon"]
               + stats["valid_documents"] + stats["no_expiry_documents"])
    assert stats["total_documents"] == buckets
    assert stats["no_expiry_documents"] >= 1
    # Pending contractor's document excluded: total equals the
    # approved contractor's documents only.
    contractor_headers = login(CONTRACTOR)
    own = client.get("/contractor/dashboard/stats",
                     headers=contractor_headers).json()
    assert stats["total_documents"] == own["total_documents"]


def test_notifications_generate_automatically_on_load():
    # A document expiring in 5 days, no manual generate call:
    # simply loading notifications must create the reminder.
    from datetime import date, timedelta
    db = SessionLocal()
    try:
        contractor = db.query(models.Contractor).filter_by(
            email=CONTRACTOR["email"]).one()
        if not db.query(models.Document).filter_by(
                document_name="Auto Reminder Doc").first():
            db.add(models.Document(
                contractor_id=contractor.id,
                document_name="Auto Reminder Doc", file_name="a.pdf",
                file_path="a.pdf",
                upload_date=date.today(),
                expiry_date=date.today() + timedelta(days=5)))
            db.commit()
    finally:
        db.close()
    headers = login(CONTRACTOR)
    first = client.get("/notifications", headers=headers)
    assert first.status_code == 200, first.text
    titles = [n["message"] for n in first.json()]
    assert any("Auto Reminder Doc" in m for m in titles)
    # Idempotent: loading again creates no duplicates.
    second = client.get("/notifications", headers=headers).json()
    assert len(second) == len(first.json())


def _make_password_user(email, password):
    db = SessionLocal()
    try:
        if not db.query(models.User).filter_by(email=email).first():
            contractor = models.Contractor(
                name="Password Tester", email=email,
                phone="7777777777", service_type="Testing")
            db.add(contractor)
            db.flush()
            db.add(models.User(
                email=email, hashed_password=hash_password(password),
                role="contractor", status="approved",
                contractor_id=contractor.id))
            db.commit()
    finally:
        db.close()
    return {"email": email, "password": password}


def test_change_password_flow():
    creds = _make_password_user(
        "change-password@example.com", "current-password-1")
    payload = {"current_password": "current-password-1",
               "new_password": "new-password-2"}

    # Unauthenticated.
    assert client.post("/me/change-password", json=payload).status_code == 401

    headers = login(creds)

    # Validation: too short, and unexpected extra field. Submitted
    # passwords must never be echoed in the 422 body.
    short = client.post(
        "/me/change-password", headers=headers,
        json={"current_password": "current-password-1",
              "new_password": "short"})
    assert short.status_code == 422
    assert "current-password-1" not in short.text
    extra = client.post(
        "/me/change-password", headers=headers,
        json={**payload, "confirm_password": "new-password-2"})
    assert extra.status_code == 422
    assert "new-password-2" not in extra.text

    # Wrong current password: generic 400 (session stays valid).
    wrong = client.post(
        "/me/change-password", headers=headers,
        json={"current_password": "wrong-password-9",
              "new_password": "new-password-2"})
    assert wrong.status_code == 400
    assert "wrong-password-9" not in wrong.text

    # Same as current is rejected.
    same = client.post(
        "/me/change-password", headers=headers,
        json={"current_password": "current-password-1",
              "new_password": "current-password-1"})
    assert same.status_code == 400

    # Success: old password stops working, new one signs in.
    ok = client.post("/me/change-password", headers=headers, json=payload)
    assert ok.status_code == 200, ok.text
    assert "new-password-2" not in ok.text
    assert client.post("/login", json=creds).status_code == 401
    login({"email": creds["email"], "password": "new-password-2"})


def test_change_password_rate_limited_like_login():
    creds = _make_password_user(
        "change-password-limit@example.com", "current-password-1")
    headers = login(creds)
    for _ in range(5):
        r = client.post(
            "/me/change-password", headers=headers,
            json={"current_password": "wrong-password-9",
                  "new_password": "new-password-2"})
        assert r.status_code == 400
    blocked = client.post(
        "/me/change-password", headers=headers,
        json={"current_password": "current-password-1",
              "new_password": "new-password-2"})
    assert blocked.status_code == 429


def test_wake_endpoint_no_db():
    response = client.get("/wake")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_database_url_loaded_from_project_dotenv():
    """Local run: DATABASE_URL only in project .env must be picked up.

    database.py is imported before security.py's load_dotenv(), so it
    must load the project .env itself. Runs in a subprocess with a
    clean environment (no DATABASE_URL) and a temporary .env.
    """
    import subprocess
    import sys
    from pathlib import Path

    import pytest

    project_root = Path(__file__).resolve().parent.parent
    env_file = project_root / ".env"
    if env_file.exists():
        pytest.skip("project .env exists; not overwriting it")
    tmp_db = os.path.join(tempfile.mkdtemp(prefix="vendorvault-env-"), "env.db")
    env_file.write_text(f"DATABASE_URL=sqlite:///{tmp_db}\n", encoding="utf-8")
    try:
        clean_env = {k: v for k, v in os.environ.items()
                     if k not in ("DATABASE_URL", "ALLOW_LOCAL_SQLITE")}
        result = subprocess.run(
            [sys.executable, "-c",
             "from app.database import DATABASE_URL; print(DATABASE_URL)"],
            cwd=project_root, env=clean_env,
            capture_output=True, text=True, timeout=60,
        )
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == f"sqlite:///{tmp_db}"
    finally:
        env_file.unlink(missing_ok=True)


def test_pending_approvals_list_and_approve_flow():
    # Regression: GET /admin/pending-contractors returned 500
    # (NameError) so admins could never see or approve pendings.
    reg = client.post("/register", json={
        "name": "Pending Approval Person",
        "company_name": "Waiting Works",
        "email": "waiting-approval@example.com",
        "password": "password123",
        "phone": "9876543211",
        "service_type": "Plumbing",
    })
    assert reg.status_code == 201, reg.text

    # The pending page polls this endpoint with the status token.
    # Before approval it must say "pending"...
    status_headers = {
        "X-Registration-Status-Token": reg.json()["status_token"]}
    before = client.get("/registration-status", headers=status_headers)
    assert before.status_code == 200
    assert before.json()["status"] == "pending"

    headers = login(ADMIN)
    r = client.get("/admin/pending-contractors", headers=headers)
    assert r.status_code == 200, r.text
    assert int(r.headers["x-total-count"]) == len(r.json())
    mine = [p for p in r.json()
            if p["email"] == "waiting-approval@example.com"]
    assert len(mine) == 1
    assert mine[0]["name"] == "Pending Approval Person"
    assert mine[0]["status"] == "pending"

    # Contractor role cannot list pendings.
    assert client.get("/admin/pending-contractors",
                      headers=login(CONTRACTOR)).status_code == 403

    # Pending account cannot sign in before approval.
    creds = {"email": "waiting-approval@example.com",
             "password": "password123"}
    assert client.post("/login", json=creds).status_code in (401, 403)

    approve = client.patch(
        f"/admin/approve-contractor/{mine[0]['user_id']}", headers=headers)
    assert approve.status_code == 200, approve.text
    assert approve.json()["status"] == "approved"

    after = client.get("/admin/pending-contractors", headers=headers)
    assert after.status_code == 200
    assert all(p["email"] != "waiting-approval@example.com"
               for p in after.json())

    # ...and after approval the same poll must say "approved", so
    # the waiting pending page updates without a manual refresh.
    status_after = client.get("/registration-status",
                              headers=status_headers)
    assert status_after.status_code == 200
    assert status_after.json()["status"] == "approved"

    # Approved contractor can now sign in.
    login(creds)


def test_admin_contractor_add_edit_delete():
    headers = login(ADMIN)
    created = client.post("/contractors", headers=headers, json={
        "name": "Crud Contractor",
        "company_name": "Crud Co",
        "email": "crud-contractor@example.com",
        "phone": "9876543212",
        "service_type": "Electrical",
    })
    assert created.status_code == 201, created.text
    cid = created.json()["id"]

    edited = client.patch(f"/contractors/{cid}", headers=headers, json={
        "name": "Crud Contractor Edited",
        "service_type": "HVAC",
    })
    assert edited.status_code == 200, edited.text
    assert edited.json()["name"] == "Crud Contractor Edited"
    assert edited.json()["service_type"] == "HVAC"

    listed = client.get("/contractors", headers=headers)
    assert any(c["id"] == cid for c in listed.json())

    deleted = client.delete(f"/contractors/{cid}", headers=headers)
    assert deleted.status_code == 200, deleted.text
    assert client.get(f"/contractors/{cid}",
                      headers=headers).status_code == 404


def test_document_upload_success_with_fake_storage(monkeypatch):
    import io

    from pypdf import PdfWriter

    import app.main as main_module

    uploaded = {}

    class FakeBucket:
        def upload(self, path, file, file_options=None):
            uploaded[path] = file

        def remove(self, paths):
            for path in paths:
                uploaded.pop(path, None)

    class FakeStorage:
        def from_(self, bucket):
            assert bucket == main_module.STORAGE_BUCKET
            return FakeBucket()

    class FakeSupabase:
        storage = FakeStorage()

    monkeypatch.setattr(main_module, "get_supabase",
                        lambda: FakeSupabase())

    headers = login(CONTRACTOR)
    db = SessionLocal()
    cid = db.query(models.Contractor).filter_by(
        email=CONTRACTOR["email"]).one().id
    other_id = db.query(models.Contractor).filter_by(
        name="Beta Works").one().id
    db.close()

    buf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    writer.write(buf)

    # Cannot upload to another contractor's profile.
    denied = client.post(
        f"/contractors/{other_id}/documents", headers=headers,
        data={"document_name": "Not Mine"},
        files={"file": ("mine.pdf", buf.getvalue(), "application/pdf")})
    assert denied.status_code == 403

    ok = client.post(
        f"/contractors/{cid}/documents", headers=headers,
        data={"document_name": "Uploaded Licence",
              "expiry_date": "2030-01-31"},
        files={"file": ("licence.pdf", buf.getvalue(), "application/pdf")})
    assert ok.status_code == 201, ok.text
    assert ok.json()["document_name"] == "Uploaded Licence"
    assert ok.json()["expiry_date"] == "2030-01-31"
    assert len(uploaded) == 1
