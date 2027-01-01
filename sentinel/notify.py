# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Where alerts go: Discord/Slack webhook, push to your phone (ntfy) and e-mail (SMTP).

Push uses ntfy (https://ntfy.sh, open source): install the ntfy app on Android or iPhone, subscribe to your topic,
done. The topic name works like a password (anyone who knows it can read the messages), so Sentinel makes a long random
one. You can also run your own ntfy server and enter its address.
E-mail goes through your mail provider's SMTP server with your login. The password is kept in notify_secrets.json
next to the settings (only readable by you), never in sentinel_state.json."""
import json
import os
import secrets
import smtplib
import ssl
import urllib.error
import urllib.request
from email.message import EmailMessage

HOME_DIR = os.getenv("KERYX_HOME") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECRETS_FILE = os.path.join(HOME_DIR, "notify_secrets.json")
NTFY_DEFAULT = "https://ntfy.sh"


def load_secrets():
    try:
        with open(SECRETS_FILE, encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_secrets(**kv):
    d = load_secrets()
    if all(d.get(k) == v for k, v in kv.items()):
        return
    d.update(kv)
    tmp = SECRETS_FILE + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2)
    os.replace(tmp, SECRETS_FILE)


def new_topic():
    return "keryx-" + secrets.token_urlsafe(18).replace("_", "x").replace("-", "y")


def subscribe_link(server, topic):
    """ntfy:// link for the Android app: opens the topic and subscribes to it (as a QR code on the screen)."""
    host = str(server or NTFY_DEFAULT).split("://", 1)[-1].rstrip("/")
    return f"ntfy://{host}/{topic}?display=Keryx+Sentinel"


def ntfy_ok(server, topic):
    return bool(topic) and str(server or "").startswith("https://") and len(topic) >= 12


def send_ntfy(server, topic, title, text, urgent=False, token=""):
    """Returns "" on success, otherwise an error text."""
    if not ntfy_ok(server, topic):
        return "push: server must start with https:// and the topic needs 12+ characters"
    # JSON publishing: titles and texts in any language (German umlauts, Russian, Chinese) arrive intact
    body = json.dumps({"topic": topic, "title": title or "Keryx Sentinel", "message": text,
                       "priority": 4 if urgent else 3, "tags": ["rotating_light" if urgent else "white_check_mark"]}).encode()
    headers = {"Content-Type": "application/json", "User-Agent": "KeryxSentinel"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        req = urllib.request.Request(server.rstrip("/") + "/", data=body, method="POST", headers=headers)
        with urllib.request.urlopen(req, timeout=10) as r:
            r.read()
        return ""
    except urllib.error.HTTPError as e:
        return f"push: HTTP {e.code}"
    except Exception as e:
        return f"push: {type(e).__name__}"


def mail_ok(cfg):
    return bool(cfg.get("host") and cfg.get("to") and (cfg.get("from") or cfg.get("user")))


def send_mail(cfg, subject, text):
    """cfg: host, port, user, password, from, to (comma separated). Port 465 = TLS from the start, else STARTTLS.
    Returns "" on success, otherwise an error text. Never sends the password without encryption."""
    if not mail_ok(cfg):
        return "e-mail: server, sender and recipient are needed"
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg.get("from") or cfg.get("user")
    msg["To"] = cfg["to"]
    msg.set_content(text)
    port = int(cfg.get("port") or 587)
    ctx = ssl.create_default_context()
    try:
        if port == 465:
            with smtplib.SMTP_SSL(cfg["host"], port, context=ctx, timeout=15) as s:
                if cfg.get("user"):
                    s.login(cfg["user"], cfg.get("password", ""))
                s.send_message(msg)
        else:
            with smtplib.SMTP(cfg["host"], port, timeout=15) as s:
                s.starttls(context=ctx)
                if cfg.get("user"):
                    s.login(cfg["user"], cfg.get("password", ""))
                s.send_message(msg)
        return ""
    except smtplib.SMTPAuthenticationError:
        return "e-mail: login refused (for Gmail use an app password)"
    except Exception as e:
        return f"e-mail: {type(e).__name__}"
