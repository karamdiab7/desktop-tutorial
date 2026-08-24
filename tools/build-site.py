#!/usr/bin/env python3
"""Build the deployable site into dist/.

WHY THIS IS AN ALLOWLIST.

The repo root is not the site. It also holds, right now:

  data/courses/*/*/questions.admin.json   questions WITH `correct`,
                                          `explanationBlocks` and `wrongWhy`
  backups/*.json                          5MB of the same, pre-migration
  assets/imported/                        51MB of question figures, referenced
                                          by nothing since they moved to Storage
  supabase/migrations/                    the schema, including every gate

Publishing the repo root would serve the entire paid question bank as static
files. Every lock in the database -- the column grants in 0008/0009, the earned-
content rule in 0032, the bucket narrowing in 0033 -- protects content that
would then be sitting one URL away in plain text.

A denylist is the obvious way to write this and the wrong one: it is defeated by
the next folder somebody adds, silently, and the failure mode is publishing paid
content. An allowlist fails the other way -- something legitimate goes missing,
which is loud and harmless.

VERIFY() IS THE POINT. The copy is easy; the gate at the end is what makes this
worth having. It exits non-zero if anything that must never ship is in dist/, so
a mistake stops the build instead of reaching the CDN.

Usage:  python tools/build-site.py [--out dist]
"""

import argparse
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---- what ships -----------------------------------------------------------

# Root files, by suffix or by exact name. The scripts are named individually
# because they are the ones the pages actually reference -- a glob would ship
# whatever else lands in the root next.
ROOT_SUFFIXES = ('.dc.html',)
ROOT_FILES = ('shell.js', 'supabase-client.js', 'support.js', 'image-slot.js')

# Directories, with the parts of them that do NOT ship.
# include_suffixes, where present, is a second allowlist inside the directory.
# _ds ships the bundle and the token stylesheets and nothing else -- its readme,
# lint config and manifest are how it was built, not what the app loads.
DIRS = {
    'assets': {'exclude_dirs': {'imported'}, 'include_suffixes': None},  # 51MB, referenced by nothing
    '_ds': {'exclude_dirs': set(), 'include_suffixes': ('.js', '.css')},
}

# The landing page. Cloudflare Pages needs an index; the app's entry is Home.
INDEX_TARGET = 'Home.dc.html'

# ---- what must never ship -------------------------------------------------

FORBIDDEN_SUFFIXES = ('.py', '.sql', '.md', '.bat', '.pyc', '.jsonl')
FORBIDDEN_NAMES = ('keyfile.txt', '.env', 'CNAME')

# This app reads no JSON off the filesystem -- the pages get their data from
# PostgREST. A JSON file in the build is either content or config, and both are
# reasons to stop. The markers say which, so the message is useful.
ANSWER_MARKERS = ('"correct"', '"explanationBlocks"', '"wrongWhy"')


def copy_tree(src, dst, exclude_dirs, include_suffixes=None):
    copied = 0
    for base, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs
                   if d not in exclude_dirs and d != '__pycache__' and not d.startswith('.')]
        for f in files:
            if f.startswith('.'):
                continue
            if include_suffixes and not f.endswith(include_suffixes):
                continue
            s = os.path.join(base, f)
            d = os.path.join(dst, os.path.relpath(s, src))
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(s, d)
            copied += 1
    return copied


def build(out):
    if os.path.isdir(out):
        try:
            shutil.rmtree(out)
        except OSError as e:
            # On Windows a server with dist/ as its working directory holds the
            # directory open and rmtree dies with a traceback that says nothing
            # about the actual cause.
            print('FAIL: could not clear %s (%s).' % (out, e), file=sys.stderr)
            print('      Something is using it -- a local server serving the '
                  'build, or a file open in an editor.', file=sys.stderr)
            return None
    os.makedirs(out)

    n_pages = 0
    for name in sorted(os.listdir(ROOT)):
        p = os.path.join(ROOT, name)
        if not os.path.isfile(p):
            continue
        if name.endswith(ROOT_SUFFIXES) or name in ROOT_FILES:
            shutil.copy2(p, os.path.join(out, name))
            n_pages += 1

    n_assets = 0
    for d, rule in DIRS.items():
        src = os.path.join(ROOT, d)
        if not os.path.isdir(src):
            print('  ! %s/ is missing from the repo' % d, file=sys.stderr)
            continue
        n_assets += copy_tree(src, os.path.join(out, d), rule['exclude_dirs'],
                              rule.get('include_suffixes'))

    headers = os.path.join(ROOT, 'deploy', '_headers')
    if not os.path.isfile(headers):
        print('FAIL: deploy/_headers is missing. Without it the host sends no '
              'cache rules and the ?v= scheme is decoration.', file=sys.stderr)
        return None
    shutil.copy2(headers, os.path.join(out, '_headers'))

    # A redirect rather than a copy of Home: two files that must stay identical
    # is a bug waiting for somebody to edit one of them.
    with open(os.path.join(out, 'index.html'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(
            '<!doctype html>\n<meta charset="utf-8">\n'
            '<meta http-equiv="refresh" content="0; url=./%s">\n'
            '<link rel="canonical" href="./%s">\n'
            '<title>777Uni</title>\n'
            '<p>Redirecting to <a href="./%s">777Uni</a>.</p>\n'
            % (INDEX_TARGET, INDEX_TARGET, INDEX_TARGET)
        )

    return {'pages': n_pages, 'assets': n_assets}


def verify(out):
    """The gate. Anything found here is a reason not to publish."""
    problems = []
    total = 0
    for base, _dirs, files in os.walk(out):
        for f in files:
            p = os.path.join(base, f)
            rel = os.path.relpath(p, out).replace('\\', '/')
            total += os.path.getsize(p)

            if f.endswith(FORBIDDEN_SUFFIXES):
                problems.append('%s: a %s file has no business in the site'
                                % (rel, os.path.splitext(f)[1]))
            if f in FORBIDDEN_NAMES:
                problems.append('%s: secret or host-control file' % rel)
            if f.endswith('.json'):
                try:
                    head = open(p, encoding='utf-8', errors='replace').read(400000)
                except OSError:
                    head = ''
                hit = [m for m in ANSWER_MARKERS if m in head]
                if hit:
                    problems.append('%s: CONTAINS ANSWER KEYS %s -- this is the '
                                    'whole reason this gate exists' % (rel, hit))
                else:
                    problems.append('%s: unexpected JSON in the build' % rel)

    for must in ('_headers', 'index.html', 'shell.js', 'Home.dc.html'):
        if not os.path.isfile(os.path.join(out, must)):
            problems.append('%s: missing from the build' % must)

    for gone in ('data', 'supabase', 'tools', 'prompts', 'backups', 'graphify-out',
                 os.path.join('assets', 'imported')):
        if os.path.exists(os.path.join(out, gone)):
            problems.append('%s/: present in the build and must not be' % gone)

    return problems, total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(ROOT, 'dist'))
    args = ap.parse_args()
    out = os.path.abspath(args.out)

    counts = build(out)
    if counts is None:
        return 2

    problems, total = verify(out)
    print('dist/  %d pages + scripts, %d asset files, %.1f MB'
          % (counts['pages'], counts['assets'], total / 1048576.0))

    if problems:
        print('\nFAIL -- do not publish this build:')
        for p in problems:
            print('  ' + p)
        return 1

    print('OK - nothing in the build that must not ship')
    return 0


if __name__ == '__main__':
    sys.exit(main())
