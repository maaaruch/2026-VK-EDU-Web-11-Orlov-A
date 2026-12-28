from html import escape
from pathlib import Path
from urllib.parse import parse_qsl

SAMPLE = Path(__file__).parent / "core/static/sample.html"


def parameters(encoded):
    pairs = parse_qsl(encoded, keep_blank_values=True)
    return "\n".join(f"{escape(key)} = {escape(value)}" for key, value in pairs)


def application(environ, start_response):
    path = environ["PATH_INFO"]
    status = "200 OK"
    if path == "/sample.html":
        body = SAMPLE.read_bytes()
    elif path == "/":
        query = parameters(environ["QUERY_STRING"])
        form = ""
        if environ["REQUEST_METHOD"] == "POST":
            size = int(environ.get("CONTENT_LENGTH") or 0)
            form = parameters(environ["wsgi.input"].read(size).decode("utf-8", errors="replace"))
        body = (f'<!doctype html><meta charset="utf-8"><title>WSGI</title>'
                f'<h1>GET</h1><pre>{query}</pre><h1>POST</h1><pre>{form}</pre>\n').encode()
    else:
        status, body = "404 Not Found", b"Not found"
    start_response(status, [("Content-Type", "text/html; charset=utf-8"),
                            ("Content-Length", str(len(body)))])
    return [body]
