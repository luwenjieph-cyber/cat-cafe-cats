"""Validate public contest previews. Original files never go into the game."""
import io
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from PIL import Image

LIMIT = 2 * 1024 * 1024
ASSET = re.compile(r"https://github\.com/user-attachments/(?:assets/[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}|files/[0-9]+/[\w.-]+\.(?:png|jpe?g|svg))(?=$|[\s)>\"'])", re.I)


def submission(body):
    # Ignore the form's headings and the permission text, even in an empty form.
    match = re.search(r"(?im)^- \[x\] ORIGINAL-ART\b", body)
    if not match:
        return None
    before, after = body[:match.start()], body[match.end():]
    if "\n" in after.rstrip() or re.search(r"(?i)://|www\.|<|!\[", after):
        return None
    urls = ASSET.findall(before)
    if len(urls) > 1:
        return None
    rest = ASSET.sub("ATTACHMENT", before)
    if re.search(r"(?i)://|www\.|//|(?:data|file|mailto|javascript):", rest):
        return None
    if urls:
        rest = re.sub(r'(?i)<img\s+[^<>]*\bsrc="ATTACHMENT"[^<>]*/?>', "", rest)
        rest = re.sub(r"!?\[[^]\n]*\]\(ATTACHMENT\)", "", rest)
        rest = rest.replace("ATTACHMENT", "")
    if re.search(r"<|!\[|\]\s*\(|^\s*\[.+\]:", rest, re.M):
        return None
    text = re.sub(r"(?im)^(?:### .*|_No response_|_No hay respuesta_)\s*$", "", rest).strip()
    if not urls and not any(c.isalnum() for c in text):
        return None
    return urls[0] if urls else ""


class AssetRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        uri = urllib.parse.urlsplit(newurl)
        if uri.scheme != "https" or uri.port not in (None, 443) or uri.username or uri.hostname not in {
            "github.com", "user-images.githubusercontent.com", "private-user-images.githubusercontent.com",
            "github-production-user-asset-6210df.s3.amazonaws.com", "github-production-user-asset-6210df.s3.us-east-1.amazonaws.com"}:
            raise ValueError("Not a GitHub image host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url):
    if not ASSET.fullmatch(url):
        raise ValueError("Use a GitHub image attachment")
    with urllib.request.build_opener(AssetRedirect()).open(url, timeout=15) as response:
        raw = response.read(LIMIT + 1)
    if not raw or len(raw) > LIMIT:
        raise ValueError("Expected one picture, at most 2 MiB")
    return raw


def check_svg(raw):
    # Strict UTF-8 subset. Never execute, embed, or render user XML in the workflow.
    text = raw.decode("utf-8-sig").strip()
    text = re.sub(r"^<\?xml\s+[^?]*\?>", "", text, count=1)
    if any(s in text for s in ("<!", "<?", "\0", "&")):
        raise ValueError("Plain static SVG only")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError("Malformed SVG") from exc
    ns = "{http://www.w3.org/2000/svg}"
    if root.tag != ns + "svg":
        raise ValueError("Expected SVG")
    shapes = {"path", "rect", "circle", "ellipse", "line", "polyline", "polygon"}
    attrs = set(("width height viewBox version x y x1 y1 x2 y2 cx cy r rx ry d points "
                 "id transform fill stroke opacity stroke-width stroke-linecap stroke-linejoin "
                 "fill-rule fill-opacity stroke-opacity stroke-miterlimit shape-rendering clip-rule").split())
    clips = {node.get("id") for node in root.iter(ns + "clipPath")}
    found = False
    for i, node in enumerate(root.iter()):
        tag = node.tag.removeprefix(ns)
        if i > 5000 or not node.tag.startswith(ns) or tag not in shapes | {"svg", "title", "desc", "g", "defs", "clipPath"}:
            raise ValueError("Unsupported SVG element")
        for key, value in node.attrib.items():
            if key == "clip-path" and (tag == "g" or tag in shapes):
                local = re.fullmatch(r"url\(#([a-zA-Z0-9_-]+)\)", value)
                if local and local[1] in clips:
                    continue
            if key not in attrs or not re.fullmatch(r"[-+ #.,%()a-zA-Z0-9\s]+", value) or "url" in value.lower():
                raise ValueError("Unsupported SVG attribute")
        if tag in shapes and node.attrib:
            found = True
    if not found:
        raise ValueError("Missing vector shapes")


def preview(raw):
    if not raw or len(raw) > LIMIT:
        raise ValueError("Invalid size")
    png = raw.startswith(b"\x89PNG\r\n\x1a\n")
    jpeg = raw.startswith(b"\xff\xd8\xff")
    if not (png or jpeg):
        check_svg(raw)
        return "SVG"
    if not raw.endswith(b"\x00\x00\x00\x00IEND\xaeB\x60\x82" if png else b"\xff\xd9"):
        raise ValueError("Trailing or truncated data")
    try:
        with Image.open(io.BytesIO(raw), formats=["PNG" if png else "JPEG"]) as im:
            if min(im.size) < 64 or max(im.size) > 1024 or getattr(im, "n_frames", 1) != 1:
                raise ValueError("Static images only, 64–1024 pixels per side")
            im.verify()
        with Image.open(io.BytesIO(raw), formats=["PNG" if png else "JPEG"]) as im:
            im.load()
            if not png:
                return "JPG"
            alpha = im.convert("RGBA").getchannel("A").getextrema()
            if alpha[1] < 150:
                raise ValueError("Blank PNG")
            return "PNG" if alpha[0] == 0 else "PNG-preview"
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("Invalid image") from exc


def classify(url):
    kind = preview(download(url))
    if "/files/" in url and url.rsplit(".", 1)[1].upper().replace("JPEG", "JPG") != kind.split("-")[0]:
        raise ValueError("Image and extension disagree")
    return kind
