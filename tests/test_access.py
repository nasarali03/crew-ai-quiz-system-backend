import pytest

PASSWORD = "testpass123"


def register(client, email, password=PASSWORD):
    return client.post("/api/auth/register", json={"email": email, "password": password, "name": "T"})


def login(client, email, password=PASSWORD):
    return client.post("/api/auth/login", data={"username": email, "password": password})


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/api/admin/students"),
        ("get", "/api/admin/quizzes"),
        ("post", "/api/admin/quiz/x/send-invitations"),
        ("delete", "/api/clear-all-quizzes"),
        ("get", "/api/video/submissions"),
        ("post", "/api/video/final-ranking"),
        ("get", "/api/quiz/debug/invitations"),
        ("post", "/api/workflow/run-video-processing-workflow"),
    ],
)
def test_protected_routes_refuse_anonymous(client, method, path):
    assert getattr(client, method)(path).status_code == 401


def test_only_the_expected_routes_are_public(client):
    """Fails when someone adds a route and forgets to protect it."""
    public = {
        f"{method.upper()} {path}"
        for path, operations in client.get("/openapi.json").json()["paths"].items()
        for method, operation in operations.items()
        if not operation.get("security")
    }
    assert public == {
        "GET /", "GET /health", "GET /api/health",
        "POST /api/auth/register", "POST /api/auth/login", "POST /api/auth/google",
        "GET /api/quiz/{token}", "GET /api/quiz/{token}/questions",
        "POST /api/quiz/{token}/submit", "GET /api/quiz/{token}/status",
        "POST /api/video/submit",
        "POST /api/auth/verify-email", "POST /api/auth/resend-verification",
    }
