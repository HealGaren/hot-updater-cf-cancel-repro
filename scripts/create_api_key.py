# Creates a client API key for the Worker.
# usage: python3 scripts/create_api_key.py
# Writes the key to .api-key and the SQL that registers it to api-key.sql. Then run:
#   npx wrangler d1 execute hu-cancel-repro-db --remote --file api-key.sql -c wrangler.cache-off.json
import base64, hashlib, os, secrets, time

b64 = lambda b: base64.urlsafe_b64encode(b).decode().rstrip("=")
key = b64(secrets.token_bytes(32))
key_hash = b64(hashlib.sha256(key.encode()).digest())
with open(".api-key", "w") as f:
    f.write(key)
os.chmod(".api-key", 0o600)
with open("api-key.sql", "w") as f:
    f.write(
        "INSERT INTO api_keys (id, hash, name, prefix, role, created_at_ms, revoked_at_ms) VALUES "
        f"('api-{b64(secrets.token_bytes(16))}', '{key_hash}', 'repro', '{key[:6]}', 'client', {int(time.time() * 1000)}, NULL);\n"
    )
print("Wrote .api-key and api-key.sql")
