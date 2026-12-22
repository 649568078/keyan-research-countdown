"""Offline checks: do not request any website."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import requests

import check_php as checker


class Response:
    def __init__(self, headers=None, body='', status=200):
        self.headers = headers or {}
        self.status_code = status
        self.encoding = 'utf-8'
        self.cookies = requests.cookies.RequestsCookieJar()
        self.body = body.encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def iter_content(self, size):
        yield self.body


class DetectionTests(unittest.TestCase):
    def inspect_response(self, response):
        with patch.object(checker, 'public_ips', return_value=['8.8.8.8']), patch.object(requests.Session, 'get', return_value=response):
            return checker.inspect({'序号': 1, '原始地址': 'https://example.org/', '规范地址': 'https://example.org/', '域名或IP': 'example.org'}, 1)

    def test_disclosed_php_and_cookie(self):
        row = self.inspect_response(Response({'X-Powered-By': 'PHP/8.3.1', 'Set-Cookie': 'PHPSESSID=secret; path=/'}))
        self.assertEqual(row['结论'], 'PHP强线索')
        self.assertIn('PHPSESSID', row['Cookie名称'])
        self.assertNotIn('secret', str(row))

    def test_external_php_link_does_not_imply_local_php(self):
        row = self.inspect_response(Response(body='<a href="https://other.example/share.php">share</a>'))
        self.assertEqual(row['结论'], '未发现PHP线索')
        self.assertIn('share.php', row['外站PHP链接'])
        self.assertEqual(row['证据'], '')

    def test_local_php_link_is_only_suspected(self):
        row = self.inspect_response(Response(body='<form action="/index.php">'))
        self.assertEqual(row['结论'], 'PHP疑似线索')

    def test_http_errors_are_unknown(self):
        self.assertEqual(self.inspect_response(Response(status=403))['结论'], '无法判断')

    def test_private_redirect_is_not_requested(self):
        def resolve(host):
            if host == 'example.org':
                return ['8.8.8.8']
            return checker.public_ips_original(host)
        with patch.object(checker, 'public_ips_original', checker.public_ips, create=True), patch.object(checker, 'public_ips', side_effect=resolve), patch.object(requests.Session, 'get', return_value=Response({'Location': 'http://10.1.2.3/'}, status=302)) as get:
            row = checker.inspect({'序号': 1, '原始地址': 'https://example.org/', '规范地址': 'https://example.org/', '域名或IP': 'example.org'}, 1)
            self.assertEqual(get.call_count, 1)
            self.assertIn('非公网', row['错误'])
            self.assertEqual(row['结论'], '无法判断')

    def test_prepare_excludes_internal_and_deduplicates_fragment(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / 'input.txt'
            file.write_text('http://10.33.3.1/\nhttp://example.org/#/a\nhttp://example.org/#/b\nFTP服务器\n', encoding='utf-8')
            targets, excluded, duplicates, notes = checker.prepare(file)
            self.assertEqual(len(targets), 1)
            self.assertEqual(len(excluded), 2)
            self.assertEqual(len(duplicates), 1)
            self.assertEqual(targets[0]['规范地址'], 'http://example.org/')


if __name__ == '__main__':
    unittest.main()
