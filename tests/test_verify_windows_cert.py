"""Tests for scripts/verify_windows_cert.sh."""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "verify_windows_cert.sh"
OPENSSL = shutil.which("openssl")


def _generate_pfx(tmp_path, subject_cn, issuer_cn, not_before, not_after):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, subject_cn)])
    issuer = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, issuer_cn)])
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(not_before)
        .not_valid_after(not_after)
        .sign(key, hashes.SHA256())
    )
    cert_path = tmp_path / "cert.pem"
    key_path = tmp_path / "key.pem"
    pfx_path = tmp_path / "cert.pfx"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    subprocess.run(
        [
            OPENSSL,
            "pkcs12",
            "-export",
            "-out",
            str(pfx_path),
            "-inkey",
            str(key_path),
            "-in",
            str(cert_path),
            "-passout",
            "pass:test-password",
        ],
        check=True,
        capture_output=True,
    )
    return pfx_path.read_bytes(), b"test-password"


def _run(env_overrides, args=(), path_prefix=None):
    env = os.environ.copy()
    env.update(env_overrides)
    if path_prefix is not None:
        env["PATH"] = f"{path_prefix}{os.pathsep}{env['PATH']}"
    # .sh files cannot be executed directly on Windows; use bash/sh when available.
    interpreter = shutil.which("bash") or shutil.which("sh")
    if interpreter:
        cmd = [interpreter, str(SCRIPT), *args]
    else:
        cmd = [str(SCRIPT), *args]
    return subprocess.run(cmd, capture_output=True, text=True, env=env)


def _env(pfx, password):
    return {
        "WINDOWS_CERTIFICATE": base64.b64encode(pfx).decode(),
        "WINDOWS_CERT_PASSWORD": password.decode(),
    }


def test_empty_environment_variables():
    result = _run({"WINDOWS_CERTIFICATE": "", "WINDOWS_CERT_PASSWORD": ""})
    assert result.returncode == 1
    assert "WINDOWS_CERTIFICATE" in result.stderr
    assert "tanımlı değil" in result.stderr


@pytest.mark.skipif(OPENSSL is None, reason="openssl not installed")
def test_self_signed_certificate(tmp_path):
    now = datetime.now(timezone.utc)
    pfx, password = _generate_pfx(tmp_path, "Self Signed", "Self Signed", now, now + timedelta(days=30))
    result = _run(_env(pfx, password))
    assert result.returncode == 1
    assert "kendinden imzalı" in (result.stderr + result.stdout)


@pytest.mark.skipif(OPENSSL is None, reason="openssl not installed")
def test_expired_certificate(tmp_path):
    now = datetime.now(timezone.utc)
    pfx, password = _generate_pfx(
        tmp_path, "Expired Signer", "Expired CA", now - timedelta(days=2), now - timedelta(days=1)
    )
    result = _run(_env(pfx, password))
    assert result.returncode == 1
    assert "süresi dolmuş" in (result.stderr + result.stdout)


@pytest.mark.skipif(OPENSSL is None, reason="openssl not installed")
def test_missing_authenticode_timestamp(tmp_path):
    now = datetime.now(timezone.utc)
    pfx, password = _generate_pfx(tmp_path, "Signer", "CA", now, now + timedelta(days=30))

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    # Use an extensionless shell script on every platform. The test always
    # invokes the .sh through bash/sh, and bash resolves the extensionless
    # name on Windows (Git Bash) as well; a .bat is not found by bash.
    fake_tool = fake_bin / "osslsigncode"
    fake_tool.write_text("#!/bin/sh\necho 'Signature verification: ok'\nexit 0\n")
    fake_tool.chmod(0o755)

    dummy = tmp_path / "dummy.exe"
    dummy.write_bytes(b"dummy")

    result = _run(_env(pfx, password), args=(str(dummy),), path_prefix=str(fake_bin))
    assert result.returncode == 1
    assert "zaman damgası yok" in (result.stderr + result.stdout)
