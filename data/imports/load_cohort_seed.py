#!/usr/bin/env python3
"""Load the captured answer distributions into question_cohort_seed.

    python data/imports/load_cohort_seed.py <folder-or-file>...   [--apply]

Without --apply it reports what it would do and writes nothing, which is the
mode to run first.

Reads the capture JSON directly rather than a converted file, because the
percentages never enter the admin schema — `mcqology_json_to_admin.py` has never
read them, so they exist only in the original session exports.

WHAT IT WILL NOT DO
  - touch question content. This writes one table of statistics and nothing
    else, so it can never collide with an Admin Console edit.
  - seed a question we do not have. The row is keyed to questions(id), and a
    capture usually contains more than was imported (deduped, or rejected).
  - guess a cohort size. See cohort_seed.py: below a bound of 10 the numbers
    say nothing and the question is skipped.

Idempotent: re-running replaces each row with the same values.
"""
import argparse
import glob
import io
import json
import os
import sys
import urllib.error
import urllib.request

IMPORTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, IMPORTS_DIR)
from cohort_seed import seed_row, cohort_bound   # noqa: E402

BASE = 'https://ylvioepdnlzkmhnsvnxs.supabase.co/rest/v1'


def get_key():
    """Same order every script in this folder uses: env, then the keyfile."""
    k = os.environ.get('SUPABASE_SERVICE_KEY', '').strip()
    if not k:
        kf = os.path.join(IMPORTS_DIR, 'keyfile.txt')
        if os.path.isfile(kf):
            with open(kf) as f:
                k = f.read().strip()
    return k


def api(key, method, path, body=None, prefer=None):
    data = json.dumps(body).encode('utf-8') if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header('apikey', key)
    req.add_header('Authorization', 'Bearer ' + key)
    req.add_header('Content-Type', 'application/json')
    if prefer:
        req.add_header('Prefer', prefer)
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read().decode('utf-8')
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        detail = e.read().decode('utf-8', 'replace')
        raise SystemExit('\nAPI error %s on %s %s:\n%s\n' % (e.code, method, path, detail))


def capture_files(paths):
    out = []
    for p in paths:
        p = os.path.expanduser(p)
        if os.path.isdir(p):
            out += sorted(glob.glob(os.path.join(p, '*.json')))
        elif p.endswith('.json'):
            out.append(p)
    return out


def collect(paths):
    """-> (rows, stats). One row per seedable question, newest capture wins."""
    rows, stats = {}, {'files': 0, 'questions': 0, 'no_distribution': 0,
                       'bound_too_small': 0, 'unfittable': 0, 'key_problem': 0}
    for path in capture_files(paths):
        try:
            payload = json.load(io.open(path, encoding='utf-8'))
        except Exception as exc:
            print('  ! unreadable, skipped: %s (%s)' % (os.path.basename(path), exc))
            continue
        stats['files'] += 1
        session = str(payload.get('session_id') or os.path.basename(path))
        data = payload.get('data') if isinstance(payload, dict) else payload
        for q in data or []:
            opts = q.get('options') or []
            if not opts:
                continue
            stats['questions'] += 1
            if any(o.get('percentage') is None for o in opts):
                stats['no_distribution'] += 1
                continue
            qid = 'mcq-%s' % q.get('id')
            row = seed_row(qid, opts)
            if row:
                row['source'] = session
                rows[qid] = row
                continue
            n, _ = cohort_bound([o.get('percentage') for o in opts])
            if n is None:
                stats['unfittable'] += 1
            elif n < 10:
                stats['bound_too_small'] += 1
            else:
                stats['key_problem'] += 1
    return rows, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('paths', nargs='+', help='capture folders or .json files')
    ap.add_argument('--apply', action='store_true', help='write to the database')
    args = ap.parse_args()

    rows, stats = collect(args.paths)

    print('capture files read        %d' % stats['files'])
    print('questions seen            %d' % stats['questions'])
    print('  no distribution         %d   (captured without answering)' % stats['no_distribution'])
    print('  bound below 10          %d   (a percentage that says nothing)' % stats['bound_too_small'])
    print('  fits no denominator     %d' % stats['unfittable'])
    print('  no single correct key   %d' % stats['key_problem'])
    print('seedable questions        %d' % len(rows))
    if rows:
        ns = sorted(r['n'] for r in rows.values())
        print('  cohort bound  min %d  median %d  max %d'
              % (ns[0], ns[len(ns) // 2], ns[-1]))

    if not args.apply:
        print('\nDRY RUN — nothing written. Re-run with --apply.')
        return 0

    key = get_key()
    if not key:
        sys.exit('No key. Set SUPABASE_SERVICE_KEY or put it in '
                 'data/imports/keyfile.txt (git-ignored).')

    payload = [{
        'question_id': r['question_id'], 'n': r['n'],
        'correct_count': r['correct_count'], 'correct_letter': r['correct_letter'],
        'by_letter': r['by_letter'], 'source': r['source'],
    } for r in rows.values()]

    # Only questions we actually hold — the row is keyed to questions(id), and a
    # capture routinely carries more than was imported (deduped, or rejected).
    have = set()
    for i in range(0, len(payload), 150):
        ids = [p['question_id'] for p in payload[i:i + 150]]
        got = api(key, 'GET', '/questions?select=id&id=in.(%s)' % ','.join(ids)) or []
        have.update(x['id'] for x in got)
    skipped = len(payload) - len(have)
    payload = [p for p in payload if p['question_id'] in have]
    print('\nquestions we hold          %d' % len(payload))
    print('  in the capture but not ours %d (nothing to attach a seed to)' % skipped)

    written = 0
    for i in range(0, len(payload), 200):
        chunk = payload[i:i + 200]
        # on_conflict is required — PostgREST infers the primary key otherwise
        api(key, 'POST', '/question_cohort_seed?on_conflict=question_id', chunk,
            prefer='resolution=merge-duplicates,return=minimal')
        written += len(chunk)
        print('  wrote %d/%d' % (written, len(payload)))
    print('done.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
