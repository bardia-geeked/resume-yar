import pdfplumber


def test_sample_pdf_contains_persian(client):
    signup = client.post(
        "/api/auth/signup",
        json={"email": "pdf@example.com", "password": "secret123"},
    )
    token = signup.json()["access_token"]
    res = client.get("/api/pdf/sample", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("application/pdf")
    assert res.content[:4] == b"%PDF"

    from pathlib import Path

    out = Path(__file__).parent / "sample_out.pdf"
    out.write_bytes(res.content)
    with pdfplumber.open(out) as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    assert "رزومه‌یار" in text or "رزومه" in text


def test_sample_pdf_requires_auth(client):
    res = client.get("/api/pdf/sample")
    assert res.status_code == 401
