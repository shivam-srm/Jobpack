"""JobPack loopback application. The only outbound action is a user-requested posting GET."""

import http.client
import json
import mimetypes
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from documents import export
from postings import extract, fetch, labeled
from review import audit
from tailor import comparison, letter, resume

ROOT = Path(__file__).resolve().parent
PORT = 3000
ORIGINS = {f"{host}:{PORT}" for host in ["127.0.0.1", "localhost"]}
FIELDS = ("name", "contact", "summary", "skills", "education", "projects", "experience")


def profile():
    path = ROOT / "private" / "master.json"
    if not path.exists():
        path = ROOT / "sample" / "master.json"
    return json.loads(path.read_text(encoding="utf-8-sig"))


def handle(route, body):
    if route == "/api/profile":
        return profile()
    if route == "/api/fetch":
        try:
            return fetch(body["url"].strip())
        except (OSError, http.client.HTTPException, LookupError, UnicodeError):
            raise ValueError(
                "The posting is unreachable or access is restricted."
            ) from None
    job = body["job"]
    master = body["master"]
    if (
        not all(isinstance(master[k], str) for k in FIELDS)
        or not master["name"].strip()
    ):
        raise ValueError("Check the name and fields in your master résumé.")
    for field in ("company", "role", "location", "jobId", "deadline"):
        if not isinstance(job.get(field, ""), str) or len(job.get(field, "")) > 300:
            raise ValueError("Keep each job detail under 300 characters.")
    if (
        not job["role"].strip()
        or not job["company"].strip()
        or not 5 <= len(job["jd"].strip()) <= 60000
    ):
        raise ValueError(
            "Enter the company, role and job description (5–60,000 characters)."
        )
    if (
        not isinstance(job.get("motivation", ""), str)
        or len(job.get("motivation", "")) > 480
    ):
        raise ValueError("Keep the personal opening under 480 characters.")
    if route in ("/api/analyze", "/api/generate", "/api/export"):
        job.update(
            extract(job["jd"], job.get("deadline", ""), job.get("sourceClosed", False))
        )
        job["location"] = job.get("location") or labeled(
            job["jd"], "location|job location"
        )
        job["jobId"] = job.get("jobId") or labeled(
            job["jd"], "job id|requisition id|job number"
        )
        if route == "/api/analyze":
            return dict(job=job, **comparison(job, master))
        if route == "/api/export":
            result = export(body["docs"], master["name"], job["company"], job["role"])
            result["review"] = audit(job, master, body["docs"], result)
            return result
        return {
            k: fn(job, master)
            for k, fn in (("resume", resume), ("letter", letter))
            if body.get("kind", "both") in (k, "both")
        }
    raise ValueError("Unknown action.")


class Local(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, data, mime="application/json"):
        payload = json.dumps(data).encode() if mime == "application/json" else data
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.headers.get("Host") not in ORIGINS:
            return self.reply(403, {})
        name = urlsplit(self.path).path.lstrip("/") or "index.html"
        path = ROOT / "static" / name
        if (
            not re.fullmatch(r"[A-Za-z0-9_-]+\.(html|css|js|woff2|svg|txt)", name)
            or not path.is_file()
        ):
            return self.reply(404, {})
        mime = {
            "js": "text/javascript",
            "svg": "image/svg+xml",
            "woff2": "font/woff2",
        }.get(path.suffix[1:], mimetypes.guess_type(name)[0])
        self.reply(200, path.read_bytes(), mime)

    def do_POST(self):
        host = self.headers.get("Host")
        if (
            host not in ORIGINS
            or self.headers.get("Origin") != "http://" + host
            or self.headers.get_content_type() != "application/json"
            or self.headers.get("X-JobPack") != "1"
        ):
            return self.reply(403, {"error": "Use the local JobPack tab."})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 1_500_000:
                raise ValueError(
                    "Request too large. Shorten the description or résumé."
                )
            data = handle(self.path, json.loads(self.rfile.read(size)))
        except ValueError as error:
            return self.reply(400, {"error": str(error)})
        except Exception:  # noqa: BLE001 - keep private document details out of HTTP errors
            return self.reply(
                500,
                {
                    "error": "Could not process this content. Check your inputs and local installation."
                },
            )
        self.reply(200, data)


if __name__ == "__main__":
    import sys
    import webbrowser

    server = ThreadingHTTPServer(("127.0.0.1", PORT), Local)
    print(
        f"JobPack is local at http://127.0.0.1:{PORT}  -  Press Ctrl+C to stop.",
        flush=True,
    )
    if "--open" in sys.argv:
        webbrowser.open(f"http://127.0.0.1:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
