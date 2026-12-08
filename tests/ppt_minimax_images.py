"""Offline checks for the presentation image generator."""
import base64
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scientific-skills/Other/ppt-master/scripts"
sys.path.insert(0, str(SCRIPTS))
from image_backends import backend_minimax as backend


class MiniMaxImages(unittest.TestCase):
    def test_h3_generation(self):
        image = b"\xff\xd8\xff" + b"mock image"
        encoded = base64.b64encode(image).decode("ascii")
        cases = [
            ("MiniMax-H3-Image", "", "https://api.minimax.cn/v1/images/generations"),
            ("MiniMax-H3-Image-Highspeed", "https://api.minimax.io/v1/image_generation",
             "https://api.minimax.io/v1/images/generations"),
            ("MiniMax-H3-Image", "https://example.com/proxy/v1/images/generations/",
             "https://example.com/proxy/v1/images/generations"),
        ]
        for model, base, endpoint in cases:
            with self.subTest(model=model, base=base), TemporaryDirectory() as directory, \
                 patch.dict(os.environ, {"MINIMAX_MODEL": model, "MINIMAX_BASE_URL": base}), \
                 patch.object(backend, "require_api_key", return_value="test"), \
                 patch.object(backend.requests, "post") as post:
                post.return_value.status_code = 200
                post.return_value.json.return_value = {"data": [{"b64_json": encoded}]}
                path = backend.generate("A diagram", "16:9", "2K", output_dir=directory)
                self.assertEqual(Path(path).read_bytes(), image)
                post.assert_called_once()
                self.assertEqual(post.call_args.args, (endpoint,))
                self.assertEqual(post.call_args.kwargs["json"], {
                    "model": model, "prompt": "A diagram", "n": 1, "response_format": "b64_json",
                    "aspect_ratio": "16:9", "area": "2K",
                })
                self.assertGreaterEqual(post.call_args.kwargs["timeout"], 600)
                self.assertFalse(post.call_args.kwargs["allow_redirects"])

    @patch.object(backend, "require_api_key", return_value="test")
    @patch.object(backend.time, "sleep")
    @patch.object(backend.requests, "post")
    def test_h3_errors_do_not_resubmit(self, post, sleep, _key):
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"data": [{"error": {"message": "image unavailable"}}]}
        with self.assertRaisesRegex(RuntimeError, "image unavailable"):
            backend.generate("A diagram", model="MiniMax-H3-Image")
        post.assert_called_once()
        sleep.assert_not_called()

    @patch.object(backend, "require_api_key", return_value="test")
    @patch.object(backend.requests, "post")
    def test_h3_unsupported_size_fails_before_submission(self, post, _key):
        with self.assertRaisesRegex(RuntimeError, "1K, 2K, or 4K"):
            backend.generate("A diagram", image_size="512px", model="MiniMax-H3-Image")
        post.assert_not_called()

    def test_legacy_response(self):
        self.assertEqual(backend._resolve_url(backend.DEFAULT_ENDPOINT), backend.DEFAULT_ENDPOINT)
        payload = {"data": {"image_base64": [base64.b64encode(b"image")]}}
        self.assertEqual(backend._extract_image_bytes(payload), b"image")


if __name__ == "__main__":
    unittest.main()
