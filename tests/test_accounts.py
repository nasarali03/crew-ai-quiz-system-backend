from conftest import run_sql
from test_access import PASSWORD, login, register

BOSS = "boss@example.com"
PROF = "prof@example.com"


def link_token(outbox):
    return outbox[-1][1].split("token=")[1]


def verify(client, token, password=PASSWORD):
    return client.post("/api/auth/verify-email", json={"token": token, "password": password})


def signed_up(client, outbox, email):
    assert register(client, email).status_code == 200
    assert outbox[-1][0] == email
    assert verify(client, link_token(outbox)).status_code == 200


def auth(client, email):
    return {"Authorization": f"Bearer {login(client, email).json()['access_token']}"}


def professor_id(client, boss):
    return client.get("/api/super/professors", headers=boss).json()[0]["id"]


def test_super_admin_needs_only_verification(client, outbox):
    register(client, BOSS)
    assert login(client, BOSS).status_code == 403
    verify(client, link_token(outbox))
    me = client.get("/api/auth/me", headers=auth(client, BOSS)).json()
    assert me["is_super_admin"] and me["status"] == "approved"


def test_professor_waits_for_approval_then_can_be_suspended(client, outbox):
    signed_up(client, outbox, BOSS)
    signed_up(client, outbox, PROF)
    assert "approval" in login(client, PROF).json()["detail"]

    boss = auth(client, BOSS)
    pid = professor_id(client, boss)
    assert client.post(f"/api/super/professors/{pid}/approve", headers=boss).status_code == 200
    assert outbox[-1][0] == PROF

    prof = auth(client, PROF)
    assert client.get("/api/admin/quizzes", headers=prof).status_code == 200
    assert client.get("/api/super/professors", headers=prof).status_code == 403
    assert client.delete("/api/clear-all-quizzes", headers=prof).status_code == 403

    client.post(f"/api/super/professors/{pid}/reject", headers=boss)
    assert client.get("/api/admin/quizzes", headers=prof).status_code == 401
    assert login(client, PROF).status_code == 403


def test_cannot_approve_an_unverified_email(client, outbox):
    signed_up(client, outbox, BOSS)
    register(client, PROF)
    boss = auth(client, BOSS)
    pid = professor_id(client, boss)
    assert client.post(f"/api/super/professors/{pid}/approve", headers=boss).status_code == 409


def test_squatter_cannot_keep_someone_elses_email(client, outbox):
    register(client, PROF, "attacker-password")
    attacker_link = link_token(outbox)
    # The owner clicks the stranger's link but does not know that password.
    assert verify(client, attacker_link).status_code == 400
    # The owner signs up over it.
    assert register(client, PROF).status_code == 200
    assert verify(client, link_token(outbox)).status_code == 200
    assert login(client, PROF, "attacker-password").status_code == 401
    assert register(client, PROF.upper()).status_code == 400


def test_verification_token_is_not_a_login_token(client, outbox):
    register(client, BOSS)
    headers = {"Authorization": f"Bearer {link_token(outbox)}"}
    verify(client, link_token(outbox))
    assert client.get("/api/admin/students", headers=headers).status_code == 401


def test_resend_does_not_reveal_accounts(client, outbox):
    register(client, PROF)
    known = client.post("/api/auth/resend-verification", json={"email": PROF})
    unknown = client.post("/api/auth/resend-verification", json={"email": "no@example.com"})
    assert known.json() == unknown.json()
    assert [to for to, _ in outbox] == [PROF, PROF]


def test_wrong_and_legacy_google_passwords_are_refused(client, outbox):
    signed_up(client, outbox, BOSS)
    assert login(client, BOSS, "nope").status_code == 401
    run_sql("UPDATE admins SET password = 'x' WHERE email = :e", e=BOSS)
    assert login(client, BOSS, "google_oauth_user").status_code == 401


def test_short_password_is_refused(client):
    assert register(client, PROF, "short").status_code == 422
