# Releasing KelimeOgren

Follow these steps for every release.

## 1. Prepare the version

1. Set `__version__` in `src/__init__.py`.
2. Add a `## [VERSION]` section to `CHANGELOG.md`.
3. Update version references in `README.md`.
4. Run the version tests:

   ```bash
   python3 -m pytest tests/test_version_consistency.py tests/test_bump_version.py -q
   ```

## 2. Prepare the Windows code-signing certificate

The release needs an OV code-signing certificate from a public CA.
A self-signed certificate must not be used.

1. Use the CSR in `~/kelimeogren-signing/code-signing.csr`.
2. After the CA issues the certificate, create these files:

   - `~/kelimeogren-signing/ca-cert.pfx`
   - `~/kelimeogren-signing/ca-cert.pass.txt`

3. If you have `cert.pem` and `key.pem`, create the `.pfx` file:

   ```bash
   openssl pkcs12 -export \
     -out ~/kelimeogren-signing/ca-cert.pfx \
     -inkey ~/kelimeogren-signing/code-signing.key \
     -in ~/kelimeogren-signing/cert.pem \
     -certfile ~/kelimeogren-signing/chain.pem \
     -passout file:~/kelimeogren-signing/ca-cert.pass.txt
   ```

## 3. Update GitHub secrets

```bash
base64 -w0 "$HOME/kelimeogren-signing/ca-cert.pfx" | \
  gh secret set WINDOWS_CERTIFICATE --repo sevinsaygi3080-tech/KelimeOgren

tr -d '\n' < "$HOME/kelimeogren-signing/ca-cert.pass.txt" | \
  gh secret set WINDOWS_CERT_PASSWORD --repo sevinsaygi3080-tech/KelimeOgren
```

## 4. Run preflight checks

```bash
./scripts/preflight_release.sh \
  --cert "$HOME/kelimeogren-signing/ca-cert.pfx" \
  --password-file "$HOME/kelimeogren-signing/ca-cert.pass.txt"
```

Do not continue unless preflight exits with `0`.

## 5. Create and push the tag

Only after preflight passes:

```bash
VERSION=$(sed -n 's/^__version__[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' src/__init__.py)
git tag "v${VERSION}"
git push origin "v${VERSION}"
```

## 6. Verify the release run

In GitHub Actions, check the release run:

- The run succeeds for `checks`, `verify-windows-cert`, `build-windows`, and `build-macos`.
- There is no self-signed certificate warning.
- The log shows two `Authenticode imzası doğrulandı` lines.
- The GitHub release contains all expected assets.

## 7. Verify the published release

Download the release assets and run:

```bash
CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
  bash scripts/verify_windows_cert.sh kelimeogren.exe KelimeOgren-v*-setup.exe
```

Also verify SHA-256 files and GitHub attestations.

## Notes

- `CHANGELOG.md` must contain a `## [VERSION]` section for the tag version.
- Set `ALLOW_GITLOG_NOTES=true` only if you intentionally want git-log release notes.
- Never release with a self-signed Windows certificate.
