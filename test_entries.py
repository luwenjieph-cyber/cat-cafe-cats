import io
import json
import unittest
from unittest.mock import patch

from PIL import Image
from notify import announcement, post
from season import board, entry, pool, review, update
from submissions import classify, preview, submission
from test_season import CLOSED, LIVE, convert, count, make

URL = "https://github.com/user-attachments/assets/01234567-89ab-4567-bcde-0123456789ab"
SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120"><circle r="40" cx="60" cy="60" fill="#ffb02d"/></svg>'


def form(text):
    return "### Idea or drawing · 想法或设计图 · Idea o dibujo\r\n\r\n" + text + "\r\n\r\n### Permission · 投稿确认 · Permiso\r\n\r\n- [X] ORIGINAL-ART — Original design"


def image(fmt, animated=False):
    im = Image.new("RGB", (96, 96), "orange")
    data = io.BytesIO()
    opts = dict(save_all=True, append_images=[Image.new("RGB", (96, 96), "red")]) if animated else {}
    im.save(data, format=fmt, **opts)
    return data.getvalue()


class Entries(unittest.TestCase):
    def test_vector_clipping(self):
        clip = b'<defs><clipPath id="eye"><path d="M0 0L0 12L12 12Z" clip-rule="evenodd"/></clipPath></defs>'
        clipped = SVG.replace(b'<circle', clip+b'<circle clip-path="url(#eye)"')
        self.assertEqual(preview(clipped), "SVG")
        for ref in (b"#missing", b"https://other.test/file.svg#eye"):
            with self.assertRaises(ValueError):
                preview(clipped.replace(b"#eye", ref))

    def test_form(self):
        for text in ("爱打盹的水獭", "Shy owl", "Un pez feliz"):
            self.assertEqual(submission(form(text)), "")
        for value in ("![drawing]("+URL+")", '<img width="200" alt="Image" src="'+URL+'" />', URL):
            self.assertEqual(submission(form("Cookie\n"+value)), URL)
        for value in ("", "_No response_", "https://other.test/a.jpg", URL+"?x", URL+" "+URL,
                      "idea [zip](https://github.com/user-attachments/files/123/a.zip)",
                      "idea ![a](file:photo.jpg)", "![gif](data:image/gif;base64,AAAA)", "idea <script>"):
            self.assertIsNone(submission(form(value)), value)
        self.assertIsNone(submission(form("x").replace("[X]", "[ ]")))

    def test_content(self):
        self.assertEqual(preview(image("JPEG")), "JPG")
        self.assertEqual(preview(image("PNG")), "PNG-preview")
        self.assertEqual(preview(SVG), "SVG")
        for bad in (image("GIF"), image("PNG", True), image("JPEG")[:-9], image("PNG")+b"PK",
                    b"PK\x03\x04", b"%PDF", b"MZ", b"x"*2097153, b"<html/>",
                    SVG.replace(b"<circle", b"<script"), SVG.replace(b"<circle", b"<image"),
                    SVG.replace(b"<circle", b'<circle onload="x"'), b"<!DOCTYPE svg>"+SVG,
                    SVG.replace(b"#ffb02d", b"url(https://example.org)")):
            with self.assertRaises(ValueError):
                preview(bad)
        with patch("submissions.download", return_value=image("JPEG")):
            with self.assertRaises(ValueError):
                classify("https://github.com/user-attachments/files/123/fake.png")

    def test_skip_invalid_before_voting(self):
        issues = [make(1), dict(make(2, 1), body=form("梦游的小象"))]
        doc = dict(current="2026-12", live=[], months={})
        def invalid(url):
            return preview(image("GIF"))
        update(doc, issues, LIVE, count, invalid)
        self.assertEqual([row["issue"] for row in doc["live"]], [2])

    def test_mixed_awards_and_notification(self):
        issues = [make(i) for i in range(1, 6)]
        issues[1]["body"] = form("戴着小草帽的鸭子")
        issues[3]["body"] = form(URL.replace("01234567", "99999999"))
        doc = dict(current="2026-12", live=[], months={})
        valid = update(doc, issues, CLOSED, count, lambda url:"SVG" if "99999999" in url else "PNG")
        with self.assertRaises(ValueError):
            announcement(doc, 2)
        review(doc, valid, 2, "approve", self.fail)
        message = announcement(doc, 2)
        self.assertEqual(message["title"], "【猫咖】2026-12 月赛入选 · P2")
        self.assertIn("第 1 名 · 6 票 · 文字创意", message["body"])
        self.assertIn("@luwenjieph-cyber", message["body"])
        self.assertNotIn("小草帽", message["body"])
        self.assertFalse(pool(doc)["rounds"])
        review(doc, valid, 3, "approve", convert)
        review(doc, valid, 4, "approve", self.fail)
        self.assertIn("入选待制图", board(doc))
        self.assertEqual(pool(doc)["rounds"][0]["winners"][0]["rank"], 2)
        with self.assertRaises(ValueError):
            review(doc, valid, 1, "approve", convert)
        with self.assertRaises(ValueError):
            review(doc, valid, 2, "publish", convert)
        review(doc, valid, 2, "publish", convert, URL)
        self.assertEqual(announcement(doc, 2), message)
        self.assertEqual([w["rank"] for w in pool(doc)["rounds"][0]["winners"]], [1, 2])
        issues[3]["state"] = "closed"
        update(doc, issues, CLOSED, count)
        with self.assertRaises(ValueError):
            announcement(doc, 4)
        with patch("notify.subprocess.run") as gh:
            gh.return_value.stdout = b""
            post(message)
            self.assertEqual(gh.call_count, 2)
            self.assertEqual(json.loads(gh.call_args.kwargs["input"]), message)
            gh.return_value.stdout = message["body"].encode()
            post(message)
            self.assertEqual(gh.call_count, 3)

    def test_jpg_waits_for_art(self):
        doc = dict(current="2026-12", live=[], months={})
        valid = update(doc, [make(1)], CLOSED, count, lambda url:"JPG")
        review(doc, valid, 1, "approve", self.fail)
        self.assertIn("图片（JPG）", announcement(doc, 1)["body"])
        self.assertFalse(pool(doc)["rounds"])
