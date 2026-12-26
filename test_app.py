import os
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from server import app


class Dashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def setUp(self):
        self.page = self.browser.new_page()
        self.page.set_default_timeout(2000)
        self.addCleanup(self.page.close)
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.goto(Path(__file__).with_name("index.html").as_uri())

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def test_demos(self):
        for i, pattern in enumerate(["timeout", "backlog", "limited", "clear"]):
            self.page.select_option("#scenario", index=i)
            self.page.click("#load")
            self.assertEqual(self.page.evaluate("summary.top"), pattern)

    def test_filter_and_export(self):
        self.page.select_option("#service", "catalog")
        self.assertEqual(self.page.evaluate("summary.server"), 0)
        with self.page.expect_download() as event:
            self.page.click("#save")
        self.assertIn("catalog | 40 events", event.value.path().read_text())

    def test_import(self):
        self.page.click("#open")
        self.page.fill("#logs", 'bad\nservice=api status=500 message="database down" latency_ms=300\n{"status":403,"duration_ms":20}')
        self.page.click("#run")
        self.assertEqual(self.page.evaluate("[dataset.skipped,summary.p95,summary.top,summary.client]"), [1,300,"database",1])
        self.page.click("#open")
        self.page.fill("#logs", "[")
        self.page.click("#run")
        self.assertIn("Invalid", self.page.inner_text("#msg"))
        self.assertEqual(self.page.evaluate("summary.requests"), 2)

    def test_exports(self):
        for raw in [
            '{"results":[{"status_code":"504","service":"api"}]}',
            '{"data":[{"attributes":{"status":"error","attributes":{"http":{"status_code":504}}}}]}',
            '{"result":{"http.status_code":"504"}}'
        ]:
            self.assertEqual(self.page.evaluate("raw=>analyze(parse(raw).rows).top",raw),"timeout")

    def test_runbook(self):
        self.page.get_by_text("Search a local runbook").click()
        self.page.fill("#book", "Kafka backlog\n\nUpstream timeout checks")
        self.page.click("#search")
        self.assertIn("timeout",self.page.inner_text("#matches"))
        self.assertNotIn("Kafka",self.page.inner_text("#matches"))

    def test_phone(self):
        self.page.set_viewport_size({"width":375,"height":800})
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_payload(self):
        self.page.route("http://localhost:8000/", lambda route: route.fulfill(
            path=Path(__file__).with_name("index.html"), content_type="text/html"))
        self.page.route("**/summary", lambda r: r.fulfill(json={"summary":"mock"}))
        self.page.goto("http://localhost:8000/")
        self.page.click("#report")
        with self.page.expect_request("**/summary") as req:
            self.page.click("#ask")
        self.assertEqual(set(req.value.post_data_json), {"requests","server","client","p95","peak","top"})


class Bridge(unittest.TestCase):
    def test_ollama(self):
        client = TestClient(app, base_url="http://localhost")
        self.assertEqual(client.get("/").status_code, 200)
        data = dict(requests=2,server=1,client=0,p95=500,peak=None,top="timeout",message="SECRET")
        with patch("httpx.AsyncClient.post") as post:
            post.return_value = httpx.Response(200,json={"response":"draft"},request=httpx.Request("POST","http://localhost"))
            self.assertEqual(client.post("/summary",json=data).json(), {"summary":"draft"})
            self.assertNotIn("SECRET", str(post.call_args))
            post.side_effect = httpx.ConnectError("offline")
            self.assertEqual(client.post("/summary",json=data).status_code,503)
        self.assertEqual(client.post("/summary",json=dict(data,top="unknown")).status_code,422)
