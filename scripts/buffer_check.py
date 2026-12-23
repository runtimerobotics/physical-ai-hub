"""Read-only check of the Buffer credentials and connected channel types."""
import collections
import json
import os
import sys
import urllib.error
import urllib.request

ENDPOINT = "https://api.buffer.com"

def query(token, statement, variables=None):
    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps({"query": statement, "variables": variables or {}}).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + token},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            result = json.load(res)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Buffer HTTP {exc.code}") from None
    except (OSError, ValueError):
        raise RuntimeError("Buffer request failed or returned invalid JSON") from None
    if result.get("errors") or not isinstance(result.get("data"), dict):
        # Never print raw responses, IDs, or credentials to public Actions logs.
        raise RuntimeError("Buffer GraphQL request failed; check the API key scopes")
    return result["data"]

def discover(token):
    account = query(token, "query { account { organizations { id } } }")
    organizations = account["account"]["organizations"]
    channels = {}
    for org in organizations:
        quoted = json.dumps(org["id"])
        data = query(token, "query { channels(input: { organizationId: " + quoted + " }) { id service } }")
        for channel in data["channels"]:
            channels[channel["id"]] = channel["service"].lower()
    return len(organizations), collections.Counter(channels.values())

def main():
    token = os.environ.get("BUFFER_API_KEY")
    if not token:
        print("BUFFER_API_KEY is not available in the workflow.", file=sys.stderr)
        return 1
    try:
        orgs, channels = discover(token)
    except (RuntimeError, KeyError, TypeError, AttributeError) as exc:
        print(str(exc) if isinstance(exc, RuntimeError) else "Unexpected Buffer response schema", file=sys.stderr)
        return 1
    print(f"Buffer API authentication successful. Organizations: {orgs}.")
    for platform in ("linkedin", "instagram", "twitter"):
        n = channels[platform]
        print(f"{platform}: {n} connected channel(s)" + ("; explicit destination selection required" if n > 1 else ""))
    print(f"Total connected channels: {sum(channels.values())}.")
    print("Read-only check: no posts created or sent.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
