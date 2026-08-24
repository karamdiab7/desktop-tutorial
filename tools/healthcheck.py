#!/usr/bin/env python3
"""777Uni - is the thing up, and is it up correctly?

WHY THIS IS NOT JUST A PING. The failure that prompted it was silent: the
Supabase project auto-paused after inactivity and the site kept serving pages
perfectly. Every HTML request returned 200. Only the data was gone, so a
plain uptime check on the site would have reported green the whole time. A
health check for this product has to touch the database, or it is checking the
wrong half.

The second thing it checks is the cache headers, for the same reason: they fail
silently too. A host that sends no Cache-Control still serves the site, and the
?v= scheme quietly stops meaning anything -- an edit goes live and simply is not
on anybody's screen. That is not visible from looking at the page.

The anon key and the project URL are READ OUT OF supabase-client.js rather than
copied here. A second copy is a second thing to forget when the key is rotated.

Usage
  python tools/healthcheck.py                          # database only
  python tools/healthcheck.py --site https://desktop-tutorial.pages.dev

Exit codes
  0  everything checked is healthy
  1  something is down or misconfigured (the reason is printed)
"""

import argparse
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIMEOUT = 20


def read_client():
    """URL and anon key, from the file the browser actually loads."""
    src = open(os.path.join(ROOT, "supabase-client.js"), encoding="utf-8").read()
    url = re.search(r"var URL = '([^']+)'", src)
    anon = re.search(r"var ANON = '([^']+)'", src)
    if not url or not anon:
        sys.exit("Could not read URL/ANON out of supabase-client.js - the shape "
                 "of that file changed, and this check has to be updated with it.")
    return url.group(1).rstrip("/"), anon.group(1)


# Cloudflare 403s the default Python-urllib user-agent before the request ever
# reaches the origin, and it does it to api.supabase.com too. A check that
# cannot tell "Cloudflare blocked me" from "the site is down" would have
# reported this site dead from the moment it went live, which is precisely the
# silent-failure class this whole file exists to catch. So: send a real one.
UA = "777uni-healthcheck/1.0 (+https://github.com/karamdiab7/desktop-tutorial)"


def get(url, headers=None, method="GET"):
    req = urllib.request.Request(url, method=method)
    req.add_header("User-Agent", UA)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.status, dict(resp.headers), resp.read()


def check_database(url, anon, problems):
    # The key itself, before the network: an expired or wrong-role key is a
    # different failure from the project being down, and says so.
    try:
        payload = anon.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload))
        if claims.get("role") != "anon":
            problems.append("the key in supabase-client.js has role=%r, not 'anon' - "
                            "a page must never carry anything else"
                            % claims.get("role"))
        else:
            print("  ok   key is anon, ref %s" % claims.get("ref"))
    except Exception as e:                                      # noqa: BLE001
        problems.append("could not decode the anon key: %s" % e)

    # A real read, not just a socket. subject_stats is the catalogue Browse
    # shows to signed-out visitors, so anon is meant to be able to read it.
    try:
        status, _h, body = get(url + "/rest/v1/subject_stats?select=subject&limit=1",
                               {"apikey": anon, "Authorization": "Bearer " + anon})
        rows = json.loads(body)
        if status != 200:
            problems.append("catalogue read returned HTTP %s" % status)
        elif not isinstance(rows, list):
            problems.append("catalogue read did not return a list: %r" % rows[:120])
        else:
            print("  ok   database answered a catalogue read")
    except urllib.error.HTTPError as e:
        problems.append("catalogue read failed: HTTP %s %s"
                        % (e.code, e.read()[:160].decode("utf-8", "replace")))
    except Exception as e:                                      # noqa: BLE001
        problems.append("database unreachable: %s. A paused project looks exactly "
                        "like this while the site itself stays up." % e)


def check_site(site, problems):
    site = site.rstrip("/")

    # Cloudflare Pages strips .html and 308s /Home.dc.html -> /Home.dc; a plain
    # file server has only the .html. Ask for both rather than assuming the
    # host, so the same check works against the deploy and against serve.py.
    # urllib only learned to follow 308 in 3.11, so do not rely on that.
    status = headers = body = None
    errors = []
    for path in ("/Home.dc", "/Home.dc.html"):
        try:
            status, headers, body = get(site + path)
            break
        except Exception as e:                                  # noqa: BLE001
            errors.append("%s: %s" % (path, e))
    if body is None:
        problems.append("site unreachable: %s" % "; ".join(errors))
        return

    if status != 200:
        problems.append("Home.dc returned HTTP %s" % status)
        return
    if b"x-dc" not in body and b"<script" not in body:
        problems.append("Home.dc served something that is not the app")
    else:
        print("  ok   site serves Home")

    cc = (headers.get("Cache-Control") or "").lower()
    if "no-cache" not in cc:
        problems.append("HTML Cache-Control is %r, not no-cache - deploy/_headers "
                        "is not in effect and every edit will be invisible until "
                        "a browser decides otherwise" % cc)
    else:
        print("  ok   HTML revalidates")

    try:
        _s, jh, _b = get(site + "/shell.js?v=healthcheck")
        jcc = (jh.get("Cache-Control") or "").lower()
        if "immutable" not in jcc:
            problems.append("shell.js Cache-Control is %r, not immutable - the ?v= "
                            "scheme is costing a request per page for nothing" % jcc)
        else:
            print("  ok   versioned assets are immutable")
    except Exception as e:                                      # noqa: BLE001
        problems.append("shell.js unreachable: %s" % e)

    # The build gate runs before publishing; this is the same question asked of
    # what is actually live, which is the only answer that counts.
    #
    # One path per CLASS of thing that must not ship, not one path total. They
    # fail together or not at all, because the realistic way this breaks is not
    # a stray file -- it is the output directory pointing at the repo root, and
    # that publishes every one of these at once. A single probe would still
    # catch that, but it would report it as "the answer keys are published" and
    # send the reader looking for a file instead of at the setting.
    leaks = [
        ("/data/courses/internal-medicine/cardiology/questions.admin.json",
         "THE ANSWER KEYS ARE PUBLISHED"),
        ("/backups/before-4th-year.json",
         "THE DATABASE BACKUPS ARE PUBLISHED"),
        ("/supabase/migrations/0049_choice_distribution.sql",
         "THE MIGRATIONS ARE PUBLISHED"),
        ("/tools/healthcheck.py",
         "THE TOOLING IS PUBLISHED"),
    ]
    # A 200 DOES NOT MEAN THE FILE IS THERE. Cloudflare Pages answers unknown
    # paths with the site's index.html and a 200, not a 404. Status alone said
    # all four of these were published on the first real deploy; all four were
    # actually the redirect stub. A check that cries wolf on every deploy gets
    # ignored, and this one was worse than useless -- a genuine leak also
    # returns 200, so it could not have told the two apart in either direction.
    #
    # So: learn what this host does with a path that certainly does not exist,
    # then treat any probe that comes back byte-identical to that as absent.
    # Hosts that return a real 404 (python -m http.server locally) give us
    # nothing to compare against, and there any 200 is a genuine leak.
    fallback = None
    try:
        _s, _h, fallback = get(site + "/__healthcheck_probe_no_such_path__")
        print("  note this host serves a 200 fallback for unknown paths; "
              "leak probes compare content, not status")
    except urllib.error.HTTPError:
        pass                       # a real 404. Good - status alone is enough.
    except Exception:                                           # noqa: BLE001
        pass

    served = []
    for leak, what in leaks:
        try:
            status, _h, body = get(site + leak)
            if fallback is not None and body == fallback:
                continue           # the host's not-found page, not the file
            problems.append("%s returns HTTP %s - %s" % (leak, status, what))
            served.append(leak)
        except urllib.error.HTTPError as e:
            if e.code not in (403, 404):
                problems.append("%s returned HTTP %s" % (leak, e.code))
        except Exception as e:                                  # noqa: BLE001
            problems.append("could not probe %s: %s" % (leak, e))

    if len(served) == len(leaks):
        problems.append("EVERY probed path is being served. That is not a stray "
                        "file -- the Pages output directory is almost certainly "
                        "the repo root instead of dist/. See deploy/README.md.")
    elif not served:
        print("  ok   nothing that must not ship is on the site (%d paths probed)"
              % len(leaks))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=os.environ.get("SITE_URL", ""),
                    help="deployed site root; skipped if not given")
    args = ap.parse_args()

    url, anon = read_client()
    problems = []

    print("database %s" % url)
    check_database(url, anon, problems)

    if args.site:
        print("site %s" % args.site)
        check_site(args.site, problems)
    else:
        print("site (skipped - pass --site once it is deployed)")

    if problems:
        print("\nUNHEALTHY:")
        for p in problems:
            print("  " + p)
        return 1

    print("\nOK - healthy")
    return 0


if __name__ == "__main__":
    sys.exit(main())
