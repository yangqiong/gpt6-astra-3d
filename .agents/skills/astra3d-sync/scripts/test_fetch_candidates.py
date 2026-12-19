import io
import os
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path
from unittest.mock import patch

import fetch_candidates as sync


class CandidateSearchTest(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_source_priority(self):
        with tempfile.TemporaryDirectory() as repo:
            Path(repo, ".env.local").write_text("TWITTERAPI_KEY=old\nBLIPBIRD_API_KEY=new\n")
            self.assertEqual(sync.load_source(repo), ("https://api.blipbird.com", "new"))
            os.environ["TWITTERAPI_KEY"] = "exported"
            self.assertEqual(sync.load_source(repo), ("https://api.twitterapi.io", "exported"))

    @patch.dict(os.environ, {"TWITTERAPI_KEY": "old", "BLIPBIRD_API_KEY": "new"})
    @patch("urllib.request.urlopen")
    def test_cursor_and_host(self, request):
        request.return_value = io.BytesIO(b'{"tweets":[]}')
        sync.api_search(sync.load_source("."), "3d & webgl", "a+b")
        req = request.call_args.args[0]
        self.assertEqual(req.host, "api.blipbird.com")
        self.assertEqual(req.get_header("X-api-key"), "new")
        self.assertNotIn("X-api-key", req.headers)  # excluded on redirect
        params = urllib.parse.parse_qs(urllib.parse.urlsplit(req.full_url).query)
        self.assertEqual(params, {"query": ["3d & webgl"], "queryType": ["Latest"], "cursor": ["a+b"]})

    @patch("urllib.request.urlopen")
    def test_failures_do_not_report_an_empty_window(self, request):
        request.side_effect = urllib.error.HTTPError("url", 410, "Gone", {}, None)
        with self.assertRaisesRegex(SystemExit, "BLIPBIRD_API_KEY"):
            sync.api_search(("https://api.twitterapi.io", "old"), "3d")
        request.assert_called_once()
        request.side_effect = None
        request.return_value = io.BytesIO(b'{"status":"error","tweets":[]}')
        with self.assertRaisesRegex(SystemExit, "search failed"):
            sync.api_search(("https://api.blipbird.com", "new"), "3d")
