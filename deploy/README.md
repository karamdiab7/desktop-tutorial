# Deploying 777Uni to Cloudflare Pages

**Project:** `777uni-app` → **https://777uni-app.pages.dev**
**Created:** 25 August 2026 over the Pages API, wired to
`karamdiab7/desktop-tutorial`, production branch `main`. Cloudflare builds from
the branch itself — no API token and no deploy workflow live in this repo.

**Two projects exist on this account: `777uni-app` and `777uni`.** Both are
wired to the same repo and branch with the same build settings, and both serve.
`777uni-app` was created after a create call for `777uni` came back "a project
with this name already exists" (Cloudflare error 8000002) at a moment when the
account listed zero projects -- so that first call had evidently landed after
all. **Pick one and delete the other**, otherwise every deploy has to be
triggered twice and the two can silently drift apart.

`desktop-tutorial` really does belong to somebody else: it is absent from
`cf-deploy.py list` while `desktop-tutorial.pages.dev` resolves and 404s. Pages
project names are globally unique across *every* Cloudflare account, and a
stranger's empty project is indistinguishable from your own being broken. That cost
real time: a stranger's `desktop-tutorial.pages.dev` resolves and returns 404,
which is indistinguishable from your own project being broken. Before debugging
a 404, confirm the project is actually **on your account** —
`GET /accounts/{id}/pages/projects` listing zero projects is the fastest way to
find out you are debugging someone else's site.

## First, the branch. This is what actually broke the first publish.

Pages deploys a **production branch**, and it defaults to the repository's
default branch. Ours was `main` — which sat at `d24f573` "Initial commit" and
contained **one file, `README.md`**. The entire product was 252 commits ahead on
`claude/test-wqbg7q`.

So Cloudflare did exactly what it was told: checked out `main`, found one
README, ran `python tools/build-site.py`, and failed because that file does not
exist on that branch. Nothing published. Every path 404.

No build-command setting can fix this, which is what makes it worth writing
down — the settings below are all correct and all useless if the branch being
built does not contain the script they name. **If the site 404s, check which
branch Pages is building before touching anything else.**

Fixed on 25 August by fast-forwarding `main` to the branch (a clean
fast-forward: `main` was a direct ancestor, 252 behind and 0 ahead). `main` is
now the real trunk and Pages' default is correct.

## The build settings, and why they are not optional

```
Build command:      python tools/build-site.py
Output directory:   dist
Root directory:     /            (leave empty)
```

**`dist/` is in `.gitignore` (line 31) and is not tracked.** That is the whole
reason the build command matters. Point Pages at `dist` with no build command
and it checks out the branch, finds no `dist`, and publishes nothing — every
path returns 404 while the project itself looks connected and healthy. That is
exactly what the first connect did, and it is not an obvious failure to read:
Cloudflare answers, so DNS and the connect both look fine.

**Do not "fix" it by setting the output directory to `/`.** Serving the repo
root publishes `questions.admin.json` (the answer keys), `backups/`, the
migrations and `tools/`. `build-site.py` exists to make that impossible: it
copies an allowlist into `dist/` and exits non-zero if a `.py`, `.sql`, `.md`,
a keyfile or any JSON reached the output. Bypassing it bypasses the only thing
standing between the answer keys and the open web.

The build needs nothing installed. It imports `argparse`, `os`, `shutil` and
`sys` and nothing else — no `pip install`, no `package.json`, no lockfile. A
clean clone of the branch was built this way on 25 August: exit 0, 28 pages,
49 asset files, 32.8 MB, leak gate clean.

Comfortably inside Pages' limits: 79 files against a cap of 20,000, largest
file 3.0 MB against a cap of 25 MB.

## After the first successful publish

1. **Set the `SITE_URL` repository variable** — GitHub → Settings → Secrets and
   variables → Actions → Variables → `SITE_URL` = `https://desktop-tutorial.pages.dev`.
   Until it is set, `.github/workflows/healthcheck.yml` runs the database half
   only. The site half is what proves the cache headers survived the host and
   that `questions.admin.json` really is unreachable in production — the build
   gate only proves what was uploaded, not what is being served.

2. **Verify from a machine, not by eye:**
   ```
   python tools/healthcheck.py --site https://desktop-tutorial.pages.dev
   ```

3. **Confirm `_headers` actually took effect.** `build-site.py` copies
   `deploy/_headers` to `dist/_headers` and refuses to build without it, but a
   file in the output is not a rule in force. On a live response expect
   `Cache-Control: no-cache` plus `X-Content-Type-Options: nosniff` and
   `X-Frame-Options: SAMEORIGIN` on a page, and
   `Cache-Control: public, max-age=31536000, immutable` on `/shell.js`. The
   pre-publish 404s carried `no-store` and neither security header, which is
   how you can tell `_headers` is being ignored rather than applied.

## What a correct deploy still cannot fix

The site serves fine with no database. Every page returns 200 whether or not
Supabase is reachable, which is the failure that went unnoticed for twenty
days. A green Pages deployment says nothing about whether anyone can sign in.
See the outage notice at the top of `CONTINUE-HERE.md`.


## Two things the first live deploy taught us

**A 200 from Pages does not mean the file exists.** Unknown paths are answered
with the site's `index.html` and a 200, not a 404. The leak probe in
`tools/healthcheck.py` read that as "the answer keys are published" and reported
all four secret classes as leaked when none of them were. It now compares the
response against a known-missing path instead of trusting the status. If you add
a probe of your own, compare content — status alone cannot tell a leak from a
miss on this host.

**Pages strips `.html`.** `/Home.dc.html` 308-redirects to `/Home.dc`. The app
works, but every internal link ending in `.dc.html` pays a redirect first. Worth
revisiting if page-to-page navigation feels slow; it is a real extra round trip
on every link, and it partly undoes the `?v=` caching work.

## Pushing is not deploying, and `git push origin main` may not push

Two ways a change silently fails to reach the site, both hit on 25 August:

**1. The wrong ref.** Work happens on `claude/test-wqbg7q`; `main` also exists
locally. `git push origin main` pushes the *local* `main`, which is stale, and
**exits 0 doing nothing** because it is already level with the remote. Four
commits sat local-only while the pushes all reported success, and the site kept
serving the old build. Push with an explicit refspec from whatever is checked
out:

```
git push origin HEAD:main
git push origin HEAD:claude/test-wqbg7q
```

Then verify rather than trust the exit code:

```
git rev-parse --short HEAD origin/main     # these must match
```

**2. The push did not trigger a build.** `deployments_enabled` is true and the
GitHub App is connected, but a push to `main` did not reliably start a
deployment. Check `deployments` before assuming, and trigger one if needed:

```
python tools/cf-deploy.py deploy 777uni-app
python tools/cf-deploy.py wait   777uni-app     # exits non-zero if it fails
python tools/cf-deploy.py logs   777uni-app     # why it failed
```

`cf-deploy.py list` is also the fastest way to answer "is this project even
mine?" -- it prints the projects on YOUR account. Zero projects means you are
debugging somebody else's website.

The surest end-to-end check is to ask the live site for something only the new
build has:

```
curl -s https://777uni-app.pages.dev/Account.dc | grep -c signOutStyle
```
