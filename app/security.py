"""Keeps the app private to this computer.

The app has no login: it only needs one, because nobody else can reach it. Every request must
1. come from this computer (a loopback address), even if the server was started on a public address;
2. be addressed to 127.0.0.1, localhost or [::1], which stops "DNS rebinding" (a website pointing its
   own domain at 127.0.0.1 so it can read the app's pages);
3. not come from another website open in your browser. A page elsewhere can't press buttons here
   (reset the plan, start grading that uses your Claude allowance) or read your data. The only
   exception: a plain link or bookmark may open the app's start page.
"""

import ipaddress

LOOPBACK_NAMES = {"localhost", "127.0.0.1", "[::1]"}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def is_loopback_ip(ip: str | None) -> bool:
    try:
        return ipaddress.ip_address((ip or "").strip("[]")).is_loopback
    except ValueError:
        return False


def _host_name(host: str) -> str:
    """'127.0.0.1:8000' -> '127.0.0.1', '[::1]:8000' -> '[::1]', 'localhost' -> 'localhost'."""
    host = host.strip().lower()
    if host.startswith("["):
        return host[: host.find("]") + 1] if "]" in host else host
    return host.rsplit(":", 1)[0]


def blocked_reason(method: str, path: str, client_ip: str | None, headers) -> str | None:
    """Why this request must be refused, or None if it may go ahead. `headers` is case-insensitive."""
    if not is_loopback_ip(client_ip):
        return "This app only accepts connections from the computer it runs on."
    host = headers.get("host") or ""
    if _host_name(host) not in LOOPBACK_NAMES:
        return "Open the app at http://127.0.0.1 (or localhost). Other addresses are refused."
    site = (headers.get("sec-fetch-site") or "").lower()
    if site in ("cross-site", "same-site"):
        opening_the_app = (method in ("GET", "HEAD") and path == "/"
                           and (headers.get("sec-fetch-mode") or "").lower() == "navigate")
        if not opening_the_app:
            return "Requests from other websites are blocked."
    origin = headers.get("origin")
    if method not in SAFE_METHODS and origin is not None and origin.lower() != f"http://{host.lower()}":
        # Browsers without Sec-Fetch-* headers still send Origin on these requests.
        return "Requests from other websites are blocked."
    return None
