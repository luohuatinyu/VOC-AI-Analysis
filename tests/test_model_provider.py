"""Offline checks for configuring and calling the model provider."""

import io
import json
import os
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import voc_workflow as workflow


DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"
TEST_KEY = "fixture-only"
REVIEW = {
    "id": "1",
    "source": "Fixture",
    "product": "Camera",
    "text": "The screen was difficult to read outdoors.",
}


def completion(content):
    return json.dumps({"choices": [{"message": {"content": content}, "finish_reason": "stop"}]})


class ModelProviderTests(unittest.TestCase):
    def test_deepseek_json_contract_and_blank_retry(self):
        settings = {
            "VOC_LLM_ENDPOINT": DEEPSEEK_URL,
            "VOC_LLM_MODEL": "deepseek-flash",
            "VOC_LLM_KEY": TEST_KEY,
        }
        responses = [completion("  "), completion('{"items": []}')]
        with patch.dict(os.environ, settings, clear=True):
            with patch.object(workflow, "fetch", side_effect=responses) as fetch:
                self.assertEqual(workflow.model_json("Analyze reviews.", [REVIEW]), {"items": []})

        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(fetch.call_args_list[0], fetch.call_args_list[1])
        url, payload, headers = fetch.call_args.args
        request = json.loads(payload)
        self.assertEqual(url, DEEPSEEK_URL)
        self.assertEqual(fetch.call_args.kwargs, {"timeout": 60})
        self.assertEqual(headers["Authorization"], "Bearer " + TEST_KEY)
        self.assertEqual(request["model"], "deepseek-flash")
        self.assertEqual(request["thinking"], {"type": "disabled"})
        self.assertEqual(request["max_tokens"], 4096)
        self.assertEqual(request["response_format"], {"type": "json_object"})
        self.assertIn("json", request["messages"][0]["content"].lower())

    def test_http_status_is_recorded_for_a_failed_batch(self):
        error = HTTPError(DEEPSEEK_URL, 402, "Insufficient balance", None, None)
        with tempfile.TemporaryDirectory() as directory, patch.object(
            workflow, "model_json", side_effect=error,
        ):
            rows, observations, errors = workflow.analyze([REVIEW], Path(directory), True, 1)
        self.assertEqual(rows[0]["decision"], "review")
        self.assertEqual(observations, [])
        self.assertEqual(errors[0]["http_status"], 402)

    def test_missing_deepseek_key_stops_before_collection(self):
        settings = {"VOC_LLM_ENDPOINT": DEEPSEEK_URL, "VOC_LLM_MODEL": "deepseek-flash"}
        args = ["voc_workflow.py", "https://detail.tmall.com/item.htm?id=12345678"]
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, settings, clear=True,
        ), patch.object(workflow.qovia, "__file__", str(Path(directory) / "qovia.py")), patch.object(
            sys, "argv", [*args, "--out", directory],
        ), patch.object(workflow, "collect_links") as collect, redirect_stderr(io.StringIO()) as stderr:
            with self.assertRaises(SystemExit) as error:
                workflow.main()
        self.assertEqual(error.exception.code, 2)
        self.assertIn("VOC_LLM_KEY", stderr.getvalue())
        collect.assert_not_called()

    def test_local_env_provider_generates_report_from_a_snapshot(self):
        requests = []

        class Provider(BaseHTTPRequestHandler):
            def do_POST(self):
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                requests.append((self.path, self.headers["Authorization"], request))
                records = json.loads(request["messages"][1]["content"])
                if isinstance(records, list):
                    response = {"items": [{
                        "key": records[0]["key"],
                        "decision": "accept",
                        "reason": "Explicit screen issue.",
                        "labels": [{
                            "kind": "痛点",
                            "topic": "户外屏幕可读性",
                            "scope": "experience",
                            "quote": records[0]["text"],
                        }],
                    }]}
                else:
                    response = {"items": [{
                        "title": "户外屏幕可读性",
                        "action": "验证强光下的屏幕可见性",
                        "metric_id": records["metrics"][0]["id"],
                    }]}
                payload = completion(json.dumps(response)).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *_):
                pass

        with tempfile.TemporaryDirectory() as directory, HTTPServer(("127.0.0.1", 0), Provider) as server:
            base = Path(directory)
            endpoint = f"http://127.0.0.1:{server.server_port}/chat/completions"
            (base / ".env").write_text(
                f"VOC_LLM_ENDPOINT={endpoint}\nVOC_LLM_MODEL=local-test\nVOC_LLM_KEY={TEST_KEY}\n",
                encoding="utf-8",
            )
            snapshot = base / "snapshot.json"
            snapshot.write_text(json.dumps({"reviews": [REVIEW]}), encoding="utf-8")
            output = base / "output"
            args = ["voc_workflow.py", "--snapshot", str(snapshot), "--out", str(output)]
            worker = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
            worker.start()
            try:
                with patch.dict(os.environ, {"VOC_LLM_MODEL": "shell-override"}, clear=True), patch.object(
                    workflow.qovia, "__file__", str(base / "qovia.py"),
                ), patch.object(sys, "argv", args), redirect_stdout(io.StringIO()):
                    self.assertEqual(workflow.main(), 0)
            finally:
                server.shutdown()
                worker.join()

            report = json.loads((output / "report-data.json").read_text(encoding="utf-8"))
            self.assertTrue((output / "report.html").is_file())
            self.assertEqual(report["coverage"][0]["accept"], 1)
            self.assertEqual(report["insights"][0]["title"], "户外屏幕可读性")
        self.assertEqual(len(requests), 2)
        for path, authorization, request in requests:
            self.assertEqual(path, "/chat/completions")
            self.assertEqual(authorization, "Bearer " + TEST_KEY)
            self.assertEqual(request["model"], "shell-override")
            self.assertNotIn("thinking", request)
