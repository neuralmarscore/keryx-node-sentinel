# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""HTTPS for phones and other devices in your home network.

The dashboard itself only listens on this PC (http://localhost:8501), so the window on this PC works as
before. Other devices reach it through this small HTTPS gateway on port 8443: every byte between the phone and this PC
is encrypted with TLS. A home network has no official certificate, so the gateway makes its own the first time
(https/cert.pem next to the settings). Browsers warn once ("not secure" / "not private"); compare the fingerprint
shown in Sentinel under "Open on your phone", accept it, and the connection is encrypted from then on.

Started by the launchers (start.bat, start.sh, the packaged program, Keryx Mining OS) next to the dashboard:
    python -m sentinel.lan_https            (runs until stopped)"""
import datetime
import hashlib
import ipaddress
import os
import socket
import ssl
import sys
import threading

HOME_DIR = os.getenv("KERYX_HOME") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CERT_DIR = os.path.join(HOME_DIR, "https")
CERT, KEY = os.path.join(CERT_DIR, "cert.pem"), os.path.join(CERT_DIR, "key.pem")
HTTPS_PORT = int(os.getenv("KERYX_HTTPS_PORT", "8443"))
APP_PORT = int(os.getenv("KERYX_PORT", "8501"))
LISTEN = os.getenv("KERYX_HTTPS_ADDRESS", "0.0.0.0")


def lan_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))     # UDP "connect" sends nothing, it only picks the outgoing interface
            ip = s.getsockname()[0]
    except OSError:
        return None
    return None if ip.startswith("127.") or ip == "0.0.0.0" else ip


def ensure_cert():
    """Makes this PC's own certificate once (EC P-384, valid 20 years). Returns False if `cryptography` is missing."""
    if os.path.isfile(CERT) and os.path.isfile(KEY):
        return True
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.x509.oid import NameOID
    except ImportError:
        return False
    os.makedirs(CERT_DIR, exist_ok=True)
    key = ec.generate_private_key(ec.SECP384R1())
    host = (socket.gethostname() or "keryx-sentinel")[:60]
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, f"Keryx Node Sentinel ({host})")])
    alt = [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
    try:
        alt.append(x509.DNSName(host.encode("idna").decode()))
    except (UnicodeError, ValueError):
        pass
    if lan_ip():
        alt.append(x509.IPAddress(ipaddress.ip_address(lan_ip())))
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=365 * 20))
            .add_extension(x509.SubjectAlternativeName(alt), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .sign(key, hashes.SHA384()))
    key_pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    fd = os.open(KEY + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(key_pem)
    with open(CERT + ".tmp", "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    os.replace(KEY + ".tmp", KEY)
    os.replace(CERT + ".tmp", CERT)
    return True


def fingerprint():
    """SHA-256 of the certificate as the browsers show it (AB:CD:…), or None."""
    try:
        with open(CERT, encoding="ascii") as f:
            der = ssl.PEM_cert_to_DER_cert(f.read())
    except (OSError, ValueError):
        return None
    h = hashlib.sha256(der).hexdigest().upper()
    return ":".join(h[i:i + 2] for i in range(0, len(h), 2))


def url():
    ip = lan_ip()
    return f"https://{ip}:{HTTPS_PORT}" if ip else None


def qr_svg(text: str) -> str:
    """QR code as SVG (green on dark, like the dashboard). Empty if the segno package is missing."""
    try:
        import segno
    except ImportError:
        return ""
    import io
    buf = io.BytesIO()
    segno.make(text, error="m").save(buf, kind="svg", scale=6, border=2, dark="#3dff5f", light="#02140a", xmldecl=False, svgns=True)
    return buf.getvalue().decode("utf-8")


def _pump(src, dst):
    try:
        while True:
            data = src.recv(65536)
            if not data:
                break
            dst.sendall(data)
    except OSError:
        pass
    finally:
        for s in (src, dst):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


def _client(raw, ctx):
    try:
        raw.settimeout(30)
        tls = ctx.wrap_socket(raw, server_side=True)
        tls.settimeout(None)
        app = socket.create_connection(("127.0.0.1", APP_PORT), timeout=10)
        app.settimeout(None)
    except (OSError, ssl.SSLError):
        try:
            raw.close()
        except OSError:
            pass
        return
    back = threading.Thread(target=_pump, args=(app, tls), daemon=True)
    back.start()
    _pump(tls, app)
    back.join(timeout=30)
    for s in (tls, app):
        try:
            s.close()
        except OSError:
            pass


def serve(ready=None, port=None):
    """Runs the gateway (blocks). Returns quietly when HTTPS cannot be offered (no `cryptography`, port taken)."""
    if not ensure_cert():
        print("Sentinel HTTPS: the 'cryptography' package is missing, phones cannot connect (pip install cryptography)")
        return
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(CERT, KEY)
    try:
        srv = socket.create_server((LISTEN, port if port is not None else HTTPS_PORT))
    except OSError as e:
        print(f"Sentinel HTTPS: port {HTTPS_PORT} is not free ({e}), phones cannot connect")
        return
    if ready is not None:
        ready.append(srv.getsockname()[1])
    while True:
        try:
            raw, _ = srv.accept()
        except OSError:
            continue
        threading.Thread(target=_client, args=(raw, ctx), daemon=True).start()


def start_background():
    threading.Thread(target=serve, daemon=True, name="sentinel-https").start()


if __name__ == "__main__":
    print(f"Sentinel HTTPS gateway: https://{lan_ip() or '<this PC>'}:{HTTPS_PORT} -> http://127.0.0.1:{APP_PORT}")
    serve()
    sys.exit(1)
