import ipaddress
import json
import socket
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

class RemoteError(RuntimeError):
    def __init__(self, status=0):
        self.status = status
        super().__init__(f"remote_error_{status}")

def public_https(url):
    p = urlsplit(url)
    if p.scheme != "https" or p.username or p.password or p.port not in (None, 443) or not p.hostname:
        raise RemoteError()
    try:
        addresses = socket.getaddrinfo(p.hostname, 443, type=socket.SOCK_STREAM)
    except OSError:
        raise RemoteError() from None
    if not addresses or any(not ipaddress.ip_address(x[4][0]).is_global for x in addresses):
        raise RemoteError()

class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        public_https(newurl)
        # Do not forward authentication or query-string secrets to another host.
        if urlsplit(req.full_url).hostname != urlsplit(newurl).hostname:
            raise RemoteError(code)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def request(url, method="GET", body=None, headers=None, limit=4_000_000):
    public_https(url)
    hs = {"User-Agent": "MorningBriefing/1.0 (+https://github.com/MorningBriefing/morning-briefing)",
          "Accept": "application/json"}
    hs.update(headers or {})
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    if data is not None:
        hs["Content-Type"] = "application/json"
    # Retrying mutations could duplicate a create/commit/issue; callers reconcile them.
    attempts = 3 if method == "GET" else 1
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url, data=data, headers=hs, method=method)
            with urllib.request.build_opener(Redirects()).open(req, timeout=25) as r:
                payload = r.read(limit + 1)
                if len(payload) > limit:
                    raise RemoteError(413)
                return payload
        except urllib.error.HTTPError as e:
            status = e.code
            e.close()
            if status not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise RemoteError(status) from None
        except (OSError, ValueError, TimeoutError):
            if attempt == attempts - 1:
                raise RemoteError() from None
        time.sleep(2 ** attempt)

def json_request(url, **kwargs):
    try:
        return json.loads(request(url, **kwargs))
    except (UnicodeError, json.JSONDecodeError):
        raise RemoteError() from None
