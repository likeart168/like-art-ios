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
        return content
    except (ValueError, KeyError, TypeError, requests.RequestException):
        return None

def fetch_active():
    now = int(time.time())
    token = jwt.encode(
        {"iss": os.environ["APPSTORE_ISSUER_ID"], "iat": now - 10, "exp": now + 300, "aud": "appstoreconnect-v1"},
        base64.b64decode(os.environ["AUTHKEY_BASE64"], validate=False),
        algorithm="ES256", headers={"kid": os.environ["APPSTORE_KEY_ID"]},
    )
    return check_store_profile({"Authorization": "Bearer " + token})

import subprocess
import datetime
import pathlib
import hashlib
import plistlib
from universal_links import signing_domains

def decoded(data):
    return plistlib.loads(subprocess.run(['security','cms','-D'],input=data,
        capture_output=True,check=True,timeout=15).stdout)

def validate(old, current):
    app='2JZCL349AG.com.likeart.app'
    for p in [old,current]:
        assert p['TeamIdentifier']==['2JZCL349AG'] and p['Entitlements']['application-identifier']==app
        assert not p.get('ProvisionedDevices') and not p.get('ProvisionsAllDevices')
        assert not p['Entitlements'].get('get-task-allow')
    assert current['Name']=='LikeArt App Store'
    assert current['ExpirationDate'] > datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    assert set(old['DeveloperCertificates']).intersection(current['DeveloperCertificates'])
    for key in ['aps-environment','com.apple.developer.applesignin','keychain-access-groups']:
        if key in old['Entitlements']:
            assert old['Entitlements'][key]==current['Entitlements'].get(key)
    try:
        signing_domains(current['Entitlements'].get('com.apple.developer.associated-domains'))
    except ValueError:
        return 'MISSING_ASSOCIATED_DOMAINS'
    return 'READY'

def select_profile():
    ref=os.environ.get('PROVISIONING_PROFILE')
    original=base64.b64decode(ref) if ref else pathlib.Path('likeart_appstore.mobileprovision').read_bytes()
    data=fetch_active()
    assert isinstance(data,bytes) and data, 'Apple profile is unavailable or not unique'
    state=validate(decoded(original),decoded(data))
    match='MATCH' if hashlib.sha256(data).digest()==hashlib.sha256(original).digest() else 'REFRESHED'
    path=pathlib.Path(os.environ['RUNNER_TEMP'])/'likeart-verified.mobileprovision'
    with path.open('xb') as fp:
        os.fchmod(fp.fileno(),0o600)
        fp.write(data)
    assert path.read_bytes()==data
    with open(os.environ['GITHUB_OUTPUT'],'a') as out:
        print('state='+state,file=out)
        print('origin='+match,file=out)
    print('Apple profile validation:',match,state)

if __name__=='__main__':
    select_profile()
