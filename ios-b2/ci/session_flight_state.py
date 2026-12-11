"""Report a safe status for this release using the App Store Connect builds API."""
import base64
import os
import re
import time

import jwt
import requests


def check_build():
    now = int(time.time())
    token = jwt.encode(
        {"iss": os.environ["APPSTORE_ISSUER_ID"], "iat": now - 10, "exp": now + 300, "aud": "appstoreconnect-v1"},
        base64.b64decode(os.environ["AUTHKEY_BASE64"], validate=False),
        algorithm="ES256", headers={"kid": os.environ["APPSTORE_KEY_ID"]},
    )
    response = requests.get(
        "https://api.appstoreconnect.apple.com/v1/builds",
        params={"filter[app]": "6777511498", "filter[version]": os.environ["BUILD_NUMBER"], "limit": 10},
        headers={"Authorization": "Bearer " + token}, timeout=30,
    )
    body = response.json()
    if response.status_code != 200:
        codes = [str(err.get("code", "")) for err in body.get("errors", [])]
        code = next((item for item in codes if re.fullmatch(r"[A-Z0-9._]+", item)), "UNKNOWN")
        return f"HTTP_{response.status_code}_{code}"
    states = [item["attributes"]["processingState"] for item in body["data"]]
    if not states:
        return "ABSENT"
    if "VALID" in states:
        return "VALID"
    if "PROCESSING" in states:
        return "PROCESSING"
    return "BUILD_REJECTED"


if __name__ == "__main__":
    state = check_build()
    print(state)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        output.write(f"state={state}\n")
