import plistlib
import sys
from pathlib import Path

PRIMARY = 'applinks:like-art.com'
WWW = 'applinks:www.like-art.com'
CAPABILITY = 'com.apple.developer.associated-domains'


def signing_domains(permitted):
    values = [permitted] if isinstance(permitted, str) else list(permitted or [])
    if not any(value in ('*', 'applinks:*', PRIMARY) for value in values):
        raise ValueError('Distribution profile does not authorize applinks:like-art.com')
    domains = [value for value in values if value not in ('*', 'applinks:*')]
    domains.append(PRIMARY)
    if '*' in values or 'applinks:*' in values:
        domains.append(WWW)
    return list(dict.fromkeys(domains))


if __name__ == '__main__':
    entitlements = plistlib.loads(Path(sys.argv[1]).read_bytes())
    if PRIMARY not in entitlements.get(CAPABILITY, []):
        raise SystemExit('The signed IPA is missing the Like Art universal link entitlement')
