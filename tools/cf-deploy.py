#!/usr/bin/env python3
"""777Uni — talk to the Cloudflare Pages project from the command line.

WHY THIS EXISTS. Pushing to `main` does NOT reliably start a Pages build, even
though the project is git-connected with deployments enabled. Every deploy on
25 August had to be triggered by hand. Without this, "I pushed it" and "it is
live" are two different facts and nothing tells you which one you have.

It also answers the question that cost the most time on the first attempt:
`list` shows the projects on YOUR account. A pages.dev name that resolves and
404s may belong to a stranger -- `desktop-tutorial.pages.dev` and
`777uni.pages.dev` both do. If `list` prints 0 projects, you are debugging
somebody else's website.

CREDENTIALS come from a file OUTSIDE this repo so they can never be committed:

    C:\\Users\\GMC\\.claude\\777uni-tokens.env

        CF_API_KEY=...            (or CF_API_TOKEN for a scoped token)
        CF_AUTH_EMAIL=...         (only needed with a Global API Key)
        CF_ACCOUNT_ID=...         (optional; discovered if absent)

Override the path with the CF_ENV_FILE environment variable.

Usage
  python tools/cf-deploy.py list                    # projects on this account
  python tools/cf-deploy.py get     777uni-app      # branch + build settings
  python tools/cf-deploy.py deploy  777uni-app      # trigger a build
  python tools/cf-deploy.py watch   777uni-app      # stages of the latest one
  python tools/cf-deploy.py logs    777uni-app      # its build log
  python tools/cf-deploy.py wait    777uni-app      # poll until it settles

Exit codes
  0  the thing asked for succeeded (for `wait`: the deployment succeeded)
  1  it failed, and the reason is printed
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

API = "https://api.cloudflare.com/client/v4"
DEFAULT_ENV = os.path.join(os.path.expanduser("~"), ".claude", "777uni-tokens.env")


def creds():
    path = os.environ.get("CF_ENV_FILE", DEFAULT_ENV)
    out = {}
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                if v.strip():
                    out[k.strip()] = v.strip()
    except IOError:
        sys.exit("No credentials file at %s (set CF_ENV_FILE to point elsewhere)." % path)
    if not (out.get("CF_API_KEY") or out.get("CF_API_TOKEN")):
        sys.exit("%s has neither CF_API_KEY nor CF_API_TOKEN." % path)
    return out


def call(method, path, body=None, account=True):
    c = creds()
    url = API + (("/accounts/" + account_id(c)) if account else "") + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    # A scoped API token is a Bearer; a Global API Key needs the account email
    # alongside it. They are different auth schemes, not two spellings of one.
    if c.get("CF_API_TOKEN"):
        req.add_header("Authorization", "Bearer " + c["CF_API_TOKEN"])
    else:
        req.add_header("X-Auth-Email", c.get("CF_AUTH_EMAIL", ""))
        req.add_header("X-Auth-Key", c["CF_API_KEY"])
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return json.loads(raw)
        except ValueError:
            # Cloudflare sometimes answers with an HTML error page. Reporting
            # "expecting value: line 1 column 1" instead of the status is how a
            # rate limit gets mistaken for a bug in this script.
            return {"success": False,
                    "errors": [{"code": e.code, "message": raw[:200].replace("\n", " ")}]}
    except Exception as e:                                      # noqa: BLE001
        return {"success": False, "errors": [{"code": 0, "message": str(e)}]}


_AID = []


def account_id(c):
    if c.get("CF_ACCOUNT_ID"):
        return c["CF_ACCOUNT_ID"]
    if _AID:
        return _AID[0]
    d = call("GET", "/accounts", account=False)
    res = d.get("result") or []
    if not d.get("success") or not res:
        sys.exit("Could not discover the account id; put CF_ACCOUNT_ID in the env file.")
    _AID.append(res[0]["id"])
    return _AID[0]


def ok(d):
    if d.get("success"):
        return d.get("result")
    for e in d.get("errors", []):
        print("  [%s] %s" % (e.get("code"), e.get("message")))
    return None


def latest(project):
    r = ok(call("GET", "/pages/projects/%s/deployments" % project))
    return (r or [None])[0]


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    proj = sys.argv[2] if len(sys.argv) > 2 else None

    if cmd == "list":
        r = ok(call("GET", "/pages/projects"))
        if r is None:
            return 1
        print("projects on this account: %d" % len(r))
        if not r:
            print("  NONE. A pages.dev name that answers but 404s is somebody "
                  "else's project, not a broken one of yours.")
        for p in r:
            print("  %-22s %-34s branch=%s build=%r out=%r"
                  % (p.get("name"), p.get("subdomain"),
                     (p.get("source") or {}).get("config", {}).get("production_branch"),
                     (p.get("build_config") or {}).get("build_command"),
                     (p.get("build_config") or {}).get("destination_dir")))
        return 0

    if not proj:
        sys.exit("Which project? e.g. python tools/cf-deploy.py %s 777uni-app" % cmd)

    if cmd == "get":
        r = ok(call("GET", "/pages/projects/" + proj))
        if r is None:
            return 1
        print(json.dumps({k: r.get(k) for k in
                          ("name", "subdomain", "production_branch",
                           "source", "build_config")}, indent=2))
        return 0

    if cmd == "deploy":
        r = ok(call("POST", "/pages/projects/%s/deployments" % proj))
        if r is None:
            return 1
        print("triggered %s  ->  %s" % (r.get("id", "")[:8], r.get("url")))
        return 0

    if cmd in ("watch", "wait"):
        deadline = time.time() + (900 if cmd == "wait" else 0)
        while True:
            d = latest(proj)
            if not d:
                print("no deployments")
                return 1
            stages = d.get("stages", [])
            print("%s  %s" % (d.get("id", "")[:8], "  ".join(
                "%s=%s" % (s.get("name"), s.get("status")) for s in stages)))
            done = [s for s in stages if s.get("name") == "deploy"]
            state = done[0].get("status") if done else None
            if state == "success":
                print("LIVE: %s" % d.get("url"))
                return 0
            if any(s.get("status") == "failure" for s in stages):
                print("FAILED — run: python tools/cf-deploy.py logs %s" % proj)
                return 1
            if cmd == "watch" or time.time() > deadline:
                return 0 if cmd == "watch" else 1
            time.sleep(15)

    if cmd == "logs":
        d = latest(proj)
        if not d:
            print("no deployments")
            return 1
        r = ok(call("GET", "/pages/projects/%s/deployments/%s/history/logs"
                    % (proj, d["id"])))
        if r is None:
            return 1
        for line in r.get("data", []):
            print(line.get("line", "").rstrip())
        return 0

    sys.exit("Unknown command %r" % cmd)


if __name__ == "__main__":
    sys.exit(main() or 0)
