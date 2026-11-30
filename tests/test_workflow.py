"""Offline checks for the documented workflow entry point."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARCHIVED_RUN = ROOT / "runs" / "taobao-voc-report-2026-11-30"
REPORT_PAGES = ["report.html", "experience.html", "audience.html", "market.html", "method.html"]


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


class EvidenceAnchors(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.ids = set()
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])


class WorkflowTests(unittest.TestCase):
    def run_workflow(self, output, *args, returncode=0):
        env = {
            key: value
            for key, value in os.environ.items()
            if key != "QOVIA_KEY" and not key.startswith("VOC_LLM_")
        }
        result = subprocess.run(
            [sys.executable, "voc_workflow.py", *args, "--out", str(output)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            encoding="utf-8",
            timeout=30,
        )
        self.assertEqual(result.returncode, returncode, result.stderr)

    def test_archived_run_replays_with_consistent_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            self.run_workflow(output, "--processed", str(ARCHIVED_RUN))

            manifest = read_json(output / "report-pages.json")
            self.assertEqual([page["file"] for page in manifest["pages"]], REPORT_PAGES)
            for page in REPORT_PAGES:
                self.assertTrue((output / page).is_file(), page)

            report = read_json(output / "report-data.json")
            accepted = {row["product"]: row["accept"] for row in report["coverage"]}
            self.assertEqual(
                accepted,
                {
                    "DJI Osmo Pocket 3": 1589,
                    "DJI Osmo Pocket 4": 121,
                    "Insta360 Luna Ultra": 302,
                },
            )
            self.assertEqual(sum(row["input"] for row in report["coverage"]), 2619)
            self.assertTrue(report["metrics"])
            evidence = EvidenceAnchors((output / "evidence.html").read_text(encoding="utf-8"))
            for metric in report["metrics"]:
                keys = set(metric["review_keys"])
                self.assertEqual(metric["numerator"], len(keys), metric["id"])
                self.assertEqual(metric["denominator"], accepted[metric["product"]], metric["id"])
                self.assertTrue(keys <= evidence.ids, metric["id"])

    def test_snapshot_without_valid_evidence_produces_diagnostics(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            snapshot = base / "snapshot.json"
            snapshot.write_text(
                json.dumps(
                    {
                        "reviews": [
                            {"id": "1", "source": "Fixture", "product": "Camera", "text": ""},
                            {
                                "id": "2",
                                "source": "Fixture",
                                "product": "Camera",
                                "text": "The screen was difficult to read outdoors.",
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )
            output = base / "report"
            self.run_workflow(output, "--snapshot", str(snapshot), "--no-model", returncode=1)

            self.assertTrue((output / "report.html").is_file())
            self.assertEqual(read_json(output / "audit.json")["release_status"], "fail")
            report = read_json(output / "report-data.json")
            self.assertEqual(report["metrics"], [])
            self.assertEqual(report["insights"], [])
            coverage = report["coverage"][0]
            self.assertEqual((coverage["accept"], coverage["exclude"], coverage["review"]), (0, 1, 1))
