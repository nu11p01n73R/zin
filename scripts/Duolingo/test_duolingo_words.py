"""Tests for duolingo_words.py. Standard library only, no network.

Run from the repo root:
    python3 -m unittest discover -s scripts/Duolingo -v
"""

import contextlib
import http.server
import io
import json
import os
import sys
import tempfile
import threading
import unittest
import unittest.mock
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import duolingo_words as dw  # noqa: E402

USER_ID = "12345"
TOKEN = "test-token"
COOKIE = "jwt_token=abc; lang=en"
BODY = {
    "lastTotalLexemeCount": 5,
    "progressedSkills": [
        {"finishedLevels": 1, "finishedSessions": 2, "skillId": {"id": "skill-1"}},
    ],
}


def config(**overrides):
    """A valid config, with keys replaced or (when None) removed."""
    values = {"cookie": COOKIE, "authorization": f"Bearer {TOKEN}",
              "user_id": USER_ID, "body": BODY}
    values.update(overrides)
    return {k: v for k, v in values.items() if v is not None}


def lexeme(text, *translations):
    return {"text": text, "translations": list(translations), "isNew": False}


# Three pages, shaped like the real learned-lexemes response.
PAGES = {
    0: [lexeme("zus", "sister", "sister's"), lexeme("vader", "father", "dad's")],
    2: [lexeme("dank u wel", "thanks", "thank you"), lexeme("wat", "what", 'say "what"')],
    4: [lexeme("Zus", "sister")],  # duplicate of "zus", different case
}
NEXT = {0: 2, 2: 4, 4: None}
TOTAL = 5


class FakeDuolingo(http.server.BaseHTTPRequestHandler):
    requests = []

    def do_POST(self):
        start = int(parse_qs(urlparse(self.path).query)["startIndex"][0])
        length = int(self.headers.get("Content-Length", 0))
        FakeDuolingo.requests.append({
            "path": urlparse(self.path).path,
            "start": start,
            "authorization": self.headers["Authorization"],
            "cookie": self.headers["Cookie"],
            "body": json.loads(self.rfile.read(length)),
        })
        if self.headers["Authorization"] != f"Bearer {TOKEN}":
            self.send_response(401)
            self.end_headers()
            return
        body = json.dumps({
            "learnedLexemes": PAGES[start],
            "pagination": {"totalLexemes": TOTAL, "nextStartIndex": NEXT[start]},
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class TempDirTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def path(self, name):
        return os.path.join(self.tmp.name, name)

    def write_config(self, content):
        path = self.path("config.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(content if isinstance(content, str) else json.dumps(content))
        return path


class LoadConfigTest(TempDirTest):
    def assert_fails(self, content, *messages):
        path = self.write_config(content)
        with self.assertRaises(SystemExit) as cm:
            dw.load_config(path)
        for message in messages:
            self.assertIn(message, str(cm.exception))

    def test_valid_config(self):
        path = self.write_config(config(cookie=f" {COOKIE} "))
        self.assertEqual(dw.load_config(path), (COOKIE, TOKEN, USER_ID, BODY))

    def test_bearer_prefix_is_optional(self):
        path = self.write_config(config(authorization=TOKEN))
        self.assertEqual(dw.load_config(path)[1], TOKEN)

    def test_numeric_user_id_is_accepted(self):
        path = self.write_config(config(user_id=12345))
        self.assertEqual(dw.load_config(path)[2], "12345")

    def test_missing_file(self):
        with self.assertRaises(SystemExit) as cm:
            dw.load_config(self.path("nope.json"))
        self.assertIn("config.json.example", str(cm.exception))

    def test_invalid_json(self):
        self.assert_fails('{"cookie": "a",', "not valid JSON")

    def test_not_an_object(self):
        self.assert_fails("[1, 2]", "must hold a JSON object")

    def test_missing_user_id(self):
        self.assert_fails(config(user_id=None), "user_id is missing")

    def test_user_id_not_digits(self):
        self.assert_fails(config(user_id="12x"), "user_id must contain digits only")

    def test_user_id_wrong_type(self):
        self.assert_fails(config(user_id=True), "user_id must be a string")

    def test_missing_body(self):
        self.assert_fails(config(body=None), "body is missing")

    def test_body_as_string_is_rejected(self):
        self.assert_fails(config(body=json.dumps(BODY)), "body must be a JSON object")

    def test_body_without_progressed_skills(self):
        self.assert_fails(config(body={"lastTotalLexemeCount": 5}),
                          "body needs progressedSkills")

    def test_example_file_lists_every_problem(self):
        example = os.path.join(os.path.dirname(dw.__file__), "config.json.example")
        with self.assertRaises(SystemExit) as cm:
            dw.load_config(example)
        for message in ("cookie is empty", "user_id is empty",
                        "authorization has no token after 'Bearer'",
                        "body needs progressedSkills"):
            self.assertIn(message, str(cm.exception))


class RowsAndCsvTest(TempDirTest):
    def test_possessives_are_dropped(self):
        self.assertEqual(dw.clean_translations(["sister", "sister's", "kim's", "s'"], 3), "sister")

    def test_translations_are_limited(self):
        self.assertEqual(dw.clean_translations(["a", "b", "c", "d"], 2), "a, b")

    def test_duplicates_are_dropped_ignoring_case(self):
        rows = dw.to_rows([lexeme("zus", "sister"), lexeme("Zus", "sister")], 3)
        self.assertEqual(rows, [("zus", "sister")])

    def test_word_without_translation_is_skipped(self):
        self.assertEqual(dw.to_rows([lexeme("zus", "sister's")], 3), [])

    def test_csv_quotes_like_anki(self):
        path = self.path("out.csv")
        dw.write_csv([("kijken", "to look"), ("zus", "sister"), ("wat", 'say "what"')], path)
        with open(path, encoding="utf-8") as f:
            self.assertEqual(f.read(),
                             'kijken,"to look"\nzus,sister\nwat,"say ""what"""\n')


class EndToEndTest(TempDirTest):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.HTTPServer(("127.0.0.1", 0), FakeDuolingo)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.real_url = dw.URL
        dw.URL = f"http://127.0.0.1:{cls.server.server_port}" + dw.URL.split("duolingo.com", 1)[1]
        # Keep the local test server reachable when a proxy is configured.
        os.environ["NO_PROXY"] = os.environ["no_proxy"] = "127.0.0.1"

    @classmethod
    def tearDownClass(cls):
        dw.URL = cls.real_url
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        super().setUp()
        FakeDuolingo.requests = []

    def run_main(self, config):
        out = self.path("duolingo.csv")
        argv = ["duolingo_words.py", "--config", self.write_config(config), "-o", out]
        with unittest.mock.patch.object(sys, "argv", argv), \
                contextlib.redirect_stderr(io.StringIO()):
            dw.main()
        return out

    def test_fetches_every_page_and_writes_csv(self):
        out = self.run_main(config())
        self.assertEqual([r["start"] for r in FakeDuolingo.requests], [0, 2, 4])
        for r in FakeDuolingo.requests:
            self.assertEqual(r["path"],
                             f"/2017-06-30/users/{USER_ID}/courses/nl-NL/en/learned-lexemes")
            self.assertEqual(r["authorization"], f"Bearer {TOKEN}")
            self.assertEqual(r["cookie"], COOKIE)
            self.assertEqual(r["body"], BODY)  # sent unchanged on every page
        with open(out, encoding="utf-8") as f:
            self.assertEqual(f.read(), 'zus,sister\nvader,father\n'
                                       '"dank u wel","thanks, thank you"\n'
                                       'wat,"what, say ""what"""\n')

    def test_bad_config_sends_no_request(self):
        with self.assertRaises(SystemExit):
            self.run_main(config(user_id=None))
        self.assertEqual(FakeDuolingo.requests, [])
        self.assertFalse(os.path.exists(self.path("duolingo.csv")))

    def test_rejected_token_exits_with_message(self):
        with self.assertRaises(SystemExit) as cm:
            self.run_main(config(authorization="wrong"))
        self.assertIn("401", str(cm.exception))
        self.assertFalse(os.path.exists(self.path("duolingo.csv")))


if __name__ == "__main__":
    unittest.main()
