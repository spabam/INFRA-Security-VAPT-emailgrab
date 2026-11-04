#!/usr/bin/env python3
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
"""Exercise the installer-packaged probe against actual HTTP responses."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import importlib.util
import re
import shlex
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]


class HttpSchemeCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='infra-email-http-compat.')
        self.source = ROOT / 'scripts' / 'web_service_discovery.py'
        self.original = self.source.read_bytes()
        self.staged = Path(self.temp.name) / self.source.name
        self.staged.write_bytes(self.original)
        installer = (ROOT / 'installer.sh').read_text()
        self.patch = re.search(
            r'^patch_emailgrab_http_scheme_compat\(\) \{\n.*?^\}',
            installer, re.M | re.S,
        ).group()
        self.apply_patch()
        sys.path.insert(0, str(ROOT / 'scripts'))
        spec = importlib.util.spec_from_file_location('packaged_http_probe', self.staged)
        self.module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.module
        spec.loader.exec_module(self.module)

    def tearDown(self):
        sys.modules.pop('packaged_http_probe', None)
        sys.path.remove(str(ROOT / 'scripts'))
        self.temp.cleanup()

    def apply_patch(self):
        result = subprocess.run(
            ['/bin/bash', '-c', self.patch + '\npatch_emailgrab_http_scheme_compat ' +
             shlex.quote(str(self.staged))], capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def probe(self, status, body):
        received = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                received.append(self.path)
                self.send_response(status)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            result = self.module.default_http_probe(
                'http://127.0.0.1:{}/probe'.format(server.server_port), 2,
            )
            self.assertEqual(received, ['/probe'])
            return result
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_apache_and_nginx_wrong_scheme_errors_are_not_crawl_endpoints(self):
        for body in (
            b"Reason: You're speaking plain HTTP to an SSL-enabled server port.",
            b'<html>The plain HTTP request was sent to HTTPS port</html>',
        ):
            with self.subTest(body=body):
                self.assertFalse(self.probe(400, body))

    def test_ordinary_error_and_auth_responses_remain_web_services(self):
        for status, body in ((400, b'Invalid query'), (401, b'Login required'),
                             (403, b'Forbidden'), (200, b'Welcome')):
            with self.subTest(status=status):
                self.assertTrue(self.probe(status, body))

    def test_private_patch_is_idempotent_and_checkout_unchanged(self):
        first = self.staged.read_bytes()
        self.apply_patch()
        self.assertEqual(self.staged.read_bytes(), first)
        self.assertEqual(self.source.read_bytes(), self.original)


if __name__ == '__main__':
    unittest.main()
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
