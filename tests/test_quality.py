import json
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import tailor
from review import extraction
from tailor import focus

FIXTURES = Path(__file__).resolve().parents[1] / "sample"


def sample_profile():
    return json.loads((FIXTURES / "master.json").read_text(encoding="utf8"))


def setUpModule():
    style = json.loads((FIXTURES / "letters.json").read_text(encoding="utf8"))
    patcher = patch.object(tailor, "STYLE", style)
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


class Quality(unittest.TestCase):
    def setUp(self):
        self.master = sample_profile()

    def pack(self, role, desc, **preferences):
        return {
            "master": self.master,
            "job": dict(role=role, company="Example Co", jd=desc, **preferences),
        }

    def test_reading_order(self):
        content = "Alex Morgan\n## Projects\n- Built a REST API."
        self.assertFalse(
            extraction(content, "Alex Morgan\nProjects\n• Built a REST\nAPI.", True)
        )
        self.assertEqual(
            extraction(content, "Alex Morgan\nBuilt a REST API.\nProjects", True),
            ["Built a REST API."],
        )

    def test_different_evidence(self):
        profile = self.pack(
            "Frontend Developer", "Required: React, JavaScript, Core Web Vitals"
        )
        result = app.handle("/api/generate", profile)
        self.assertIn("Example Studio", result["letter"])
        self.assertIn("IndexLab", result["letter"])
        self.assertNotIn("hardware", result["letter"])
        self.assertLess(
            result["resume"].index("## Experience"),
            result["resume"].index("## Projects"),
        )
        self.assertIn(
            "Core Web Vitals", result["resume"].split("## Technical Skills")[0]
        )
        self.master["summary"] = "Edited summary by applicant."
        self.assertIn(
            self.master["summary"], app.handle("/api/generate", profile)["resume"]
        )

    def test_focus_and_interest_are_editable(self):
        request = self.pack(
            "Software Engineer",
            "Required: JavaScript and AI tools",
            motivation="I want to improve code search for large projects.",
        )
        default = app.handle("/api/generate", request)
        self.assertEqual(focus(request["job"]), "general")
        self.assertIn(request["job"]["motivation"], default["letter"])
        self.assertNotIn(request["job"]["motivation"], default["resume"])
        request["job"]["focus"] = "full"
        edited = app.handle("/api/generate", request)
        self.assertLess(
            edited["resume"].index("FieldNotes"), edited["resume"].index("IndexLab")
        )
        self.assertIn("Example Studio", edited["letter"])

    def test_missing_evidence_stays_missing(self):
        data = self.pack(
            "Backend Engineer",
            "Required: Docker, PostgreSQL, Rust, integration testing",
        )
        docs = app.handle("/api/generate", data)
        docs["resume"] = (
            docs["resume"].replace("Docker, ", "") + "\n- Increased throughput by 97%."
        )
        result = app.handle("/api/export", dict(**data, docs=docs))["review"]
        self.assertIn("Docker", result["omitted"])
        self.assertEqual(
            set(result["unverified"]), {"Rust", "PostgreSQL", "Integration testing"}
        )
        self.assertTrue(any("97%" in item for item in result["warnings"]))
        self.assertNotIn("PostgreSQL", docs["resume"])

    def test_reject_removed_source(self):
        self.master["projects"] = (
            "FieldNotes\nBuilt a sharing tool.\n\nIndexLab\nBuilt a review interface."
        )
        data = self.pack("Backend Engineer", "Required: REST APIs")
        docs = app.handle("/api/generate", data)
        self.assertNotIn("presigned", docs["resume"] + docs["letter"])
        self.assertNotIn("webhook listeners", docs["resume"] + docs["letter"])

    def test_pdf_checks_for_specialties(self):
        tests = [
            (
                "AI Developer Tools Engineer",
                "Required: RAG, LLMs, Python, GitHub, webhooks, MongoDB Atlas Vector Search",
            ),
            (
                "Backend Engineer",
                "Required: Express.js, JWT authentication, Node.js, REST APIs, Docker, AWS S3",
            ),
            (
                "Full-stack Developer",
                "Required: JavaScript, React, Express.js, MongoDB, Node.js",
            ),
            ("Quality Assurance Engineer", "Required: Unit Testing, SDLC, Python, Git"),
            (
                "Frontend Developer",
                "Required: JavaScript, Next.js, React, CSS, HTML, Core Web Vitals, Bootstrap",
            ),
        ]
        for role, jd in tests:
            with self.subTest(role=role):
                data = self.pack(role, jd)
                docs = app.handle("/api/generate", data)
                result = app.handle("/api/export", dict(**data, docs=docs))
                checks = result["review"]
                self.assertFalse(checks["warnings"])
                self.assertFalse(checks["omitted"])
                self.assertFalse(checks["unverified"])
                self.assertGreaterEqual(len(checks["included"]), 4)
                for kind in ("letter", "resume"):
                    self.assertEqual(result[kind]["pages"], 1)
                    self.assertIn(role, result[kind]["text"])
                    self.assertIn("Example Co", result[kind]["text"])
