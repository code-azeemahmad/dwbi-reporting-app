"""End-to-end API smoke test against a running LOCAL stack seeded with `app.cli seed --demo`.

Run: docker compose exec -T backend python scripts/smoke_test.py
Uses SEED_DEMO_PASSWORD from the environment and never prints it. Creates one issue per run.
"""

import base64
import os
import sys

import httpx

BASE = "http://127.0.0.1:8000/api/v1"
ORIGIN = {"Origin": "http://localhost:3000"}
PW = os.environ["SEED_DEMO_PASSWORD"]
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)
ok = 0


def check(label, cond, extra=""):
    global ok
    print(("PASS " if cond else "FAIL ") + label + (f" ({extra})" if extra and not cond else ""))
    if not cond:
        sys.exit(1)
    ok += 1


def login(email):
    c = httpx.Client(base_url=BASE, headers=ORIGIN, timeout=20)
    r = c.post("/auth/login", json={"email": email, "password": PW})
    check(f"login {email}", r.status_code == 200, r.text[:200])
    check(f"  HttpOnly cookies for {email}", "httponly" in r.headers.get("set-cookie", "").lower())
    return c


teacher, teacher2 = login("teacher@example.edu"), login("teacher2@example.edu")
officer, chairman = login("officer@example.edu"), login("chairman@example.edu")
maint = login("maintenance@example.edu")

me = teacher.get("/auth/me").json()
dept = next(g["department_id"] for g in me["roles"] if g["role"] == "teacher")
building = teacher.get("/buildings", params={"department_id": dept}).json()
building = (building["items"] if isinstance(building, dict) else building)[0]
floors = teacher.get("/floors", params={"building_id": building["id"]}).json()
floor = (floors["items"] if isinstance(floors, dict) else floors)[0]
rooms = teacher.get("/rooms", params={"floor_id": floor["id"]}).json()
room = (rooms["items"] if isinstance(rooms, dict) else rooms)[0]
cats = teacher.get("/categories").json()
cats = cats["items"] if isinstance(cats, dict) else cats
cat = next(c for c in cats if not c["is_financial"])

bad = teacher.post("/uploads", files={"file": ("x.png", b"GIF89a....", "image/png")})
check("spoofed PNG rejected", bad.status_code in (400, 422), bad.text[:200])
up = teacher.post("/uploads", files={"file": ("photo.png", PNG, "image/png")})
check("upload PNG", up.status_code == 201, up.text[:200])

r = teacher.post(
    "/issues",
    json={
        "department_id": dept,
        "building_id": building["id"],
        "floor_id": floor["id"],
        "room_id": room["id"],
        "category_id": cat["id"],
        "title": "Smoke: projector flickers",
        "description": "Projector in the room flickers constantly.",
        "priority": "high",
        "upload_ids": [up.json()["id"]],
    },
)
check("create issue with image", r.status_code == 201, r.text[:300])
issue = r.json()
iid = issue["id"]
print("     issue number:", issue["issue_number"])

imgs = teacher.get(f"/issues/{iid}/images").json()
url = imgs[0]["url"]
img = httpx.get(url if url.startswith("http") else "http://127.0.0.1:8000" + url)
check("signed image URL serves bytes", img.status_code == 200 and img.content == PNG)
check("  nosniff header on file", img.headers.get("x-content-type-options") == "nosniff")
check("other teacher gets 404 (no IDOR)", teacher2.get(f"/issues/{iid}").status_code == 404)
check(
    "other teacher cannot comment",
    teacher2.post(f"/issues/{iid}/comments", json={"content": "x"}).status_code == 404,
)
check(
    "teacher cannot approve",
    teacher.patch(f"/issues/{iid}/status", json={"status": "under_review"}).status_code == 403,
)


def status(c, target, **kw):
    r = c.patch(f"/issues/{iid}/status", json={"status": target, **kw})
    check(f"-> {target}", r.status_code == 200, r.text[:300])


status(officer, "under_review")
status(officer, "approved")
staff = officer.get("/users/maintenance-staff", params={"department_id": dept}).json()
r = officer.post(
    f"/issues/{iid}/assignments", json={"assigned_to": staff[0]["id"], "notes": "Please check bulb"}
)
check("assign to maintenance", r.status_code == 201, r.text[:300])
r = officer.post(
    f"/issues/{iid}/comments",
    json={"content": "Internal: vendor quote pending", "visibility": "internal"},
)
check("officer internal comment", r.status_code == 201, r.text[:200])
check("maintenance sees assigned issue", maint.get(f"/issues/{iid}").status_code == 200)
status(maint, "in_progress")
status(maint, "resolved")
status(officer, "closed")

comments = teacher.get(f"/issues/{iid}/comments").json()
items = comments["items"] if isinstance(comments, dict) else comments
check(
    "teacher never sees internal comments",
    all(c["visibility"] == "reporter_visible" for c in items),
)
hist = teacher.get(f"/issues/{iid}/history").json()
hist = hist["items"] if isinstance(hist, dict) else hist
check("history has every transition", len(hist) >= 7, str(len(hist)))
notes = teacher.get("/notifications/unread-count")
check(
    "teacher got notifications", notes.status_code == 200 and notes.json()["unread"] > 0, notes.text
)
d = chairman.get("/dashboard/chairman")
check("chairman dashboard", d.status_code == 200)
check(
    "teacher cannot open chairman dashboard", teacher.get("/dashboard/chairman").status_code == 403
)
check("teacher cannot list users", teacher.get("/users").status_code == 403)
evil = httpx.post(
    BASE + "/auth/logout", headers={"Origin": "https://evil.example"}, cookies=dict(teacher.cookies)
)
check("cross-origin POST blocked (CSRF)", evil.status_code == 403)
r = teacher.post("/auth/logout")
check("logout", r.status_code in (200, 204))
check("access after logout denied", teacher.get("/auth/me").status_code == 401)
print(f"\n{ok} checks passed")
