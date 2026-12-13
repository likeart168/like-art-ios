"""Report a safe status for this release using the App Store Connect builds API."""
import base64
import os
import re
import time

import jwt
import requests



def check_store_profile(headers):
    """Check read access for this app. Never log the Apple response or profile."""
    import hashlib
    import base64
    import hmac
    try:
        response = requests.get(
            "https://api.appstoreconnect.apple.com/v1/profiles",
            params={
                "filter[name]": "LikeArt App Store",
                "filter[profileType]": "IOS_APP_STORE",
                "filter[profileState]": "ACTIVE",
                "fields[profiles]": "name,profileContent,profileType,profileState",
                "limit": 2,
            }, headers=headers, allow_redirects=False, timeout=20,
        )
        if response.status_code != 200:
            return f"HTTP_{response.status_code}"
        results = response.json()["data"]
        if len(results) != 1:
            return "NO_UNIQUE_MATCH"
        item = results[0]["attributes"]
        if (item.get("name") != "LikeArt App Store" or item.get("profileType") != "IOS_APP_STORE"
                or item.get("profileState") != "ACTIVE"):
            return "UNEXPECTED"
        content = base64.b64decode(item["profileContent"], validate=True)
        if not content or len(content) > 1024 * 1024:
            return "INVALID_CONTENT"
        current = os.environ["CURRENT_STORE_PROFILE_DIGEST"]
        return "MATCH" if hmac.compare_digest(hashlib.sha256(content).hexdigest(), current) else "DIFFERENT"
    except (ValueError, KeyError, TypeError, requests.RequestException):
        return "UNAVAILABLE"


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
    if response.status_code == 200 and os.environ.get("CURRENT_STORE_PROFILE_DIGEST"):
        source = check_store_profile({"Authorization": "Bearer " + token})
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            output.write(f"source={source}\n")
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
