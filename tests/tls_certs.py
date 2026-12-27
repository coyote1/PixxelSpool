"""Certificates for tests, made on the spot: signed by themselves or by an issuer that this process trusts like a public one."""
import datetime
import ipaddress
import os
import ssl

from helper import DATA
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

_no = 0


def _make(name: str, days: tuple, issuer=None, ca=False):
    key, now, part = ec.generate_private_key(ec.SECP256R1()), datetime.datetime.now(datetime.timezone.utc), datetime.timedelta
    who = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, name)])
    try:
        alt = x509.IPAddress(ipaddress.ip_address(name))
    except ValueError:
        alt = x509.DNSName(name)
    signer = issuer[0] if issuer else key
    b = (x509.CertificateBuilder().subject_name(who).issuer_name(issuer[1].subject if issuer else who).public_key(key.public_key())
         .serial_number(x509.random_serial_number()).not_valid_before(now + part(days=days[0])).not_valid_after(now + part(days=days[1]))
         .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
         .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
         .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()), critical=False))
    if ca:
        b = b.add_extension(x509.KeyUsage(True, False, False, False, False, True, True, False, False), critical=True)
    else:
        b = b.add_extension(x509.SubjectAlternativeName([alt]), critical=False)
    return key, b.sign(signer, hashes.SHA256())


_CA = _make("Test issuer", (-9, 900), ca=True)
with open(f"{DATA}/issuer.pem", "wb") as f:
    f.write(_CA[1].public_bytes(serialization.Encoding.PEM))
os.environ["SSL_CERT_FILE"] = f"{DATA}/issuer.pem"


class Cert:
    """name: what it is made out to. public: signed by the trusted issuer. days: valid from, until. ctx: for a server, sha256: its fingerprint"""

    def __init__(self, name: str = "localhost", public: bool = False, days: tuple = (-5, 60), tls=None):
        global _no
        _no += 1
        key, crt = _make(name, days, _CA if public else None)
        path = f"{DATA}/server-{_no}.pem"
        with open(path, "wb") as f:
            f.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
                    + crt.public_bytes(serialization.Encoding.PEM))
        self.sha256 = crt.fingerprint(hashes.SHA256()).hex()
        self.ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.ctx.load_cert_chain(path)
        self.ctx.num_tickets = 0            # a server that never takes a session up again
        if tls:
            self.ctx.maximum_version = tls
