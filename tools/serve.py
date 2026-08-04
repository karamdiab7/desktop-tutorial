#!/usr/bin/env python3
"""The local server for 777Uni, with cache headers that tell the truth.

    python tools/serve.py [port]          (default 8000)

`python -m http.server` sends no Cache-Control at all. That is not "no caching"
— it is worse, because a browser with no instruction falls back to a HEURISTIC:
it invents a freshness lifetime (commonly a tenth of the file's age) and serves
the page from disk without asking. So an edit to a .dc.html file can be live on
disk, committed, and simply not on screen, with no error anywhere to say so.

That cost real time twice in one session. The shared scripts were versioned with
?v= to fix exactly this, and it worked for them — and then the PAGE that carries
those tags turned out to be cached too, so the new version query never arrived
and the fix looked like it had failed.

Two rules, and they are opposites on purpose:

  HTML            no-cache. Not "do not store" — store it, but revalidate every
                  time. The server answers an unchanged file with a 304 and no
                  body, so this costs one small round trip and nothing else.

  ?v=… requests   immutable, one year. A versioned URL names one exact build of
                  a file, so it can never go stale: when the file changes the
                  version changes, and that is a different URL. This is the half
                  that makes ?v= worth having, and without it the version query
                  is decoration.

Everything else revalidates, which is the safe default for a file whose name
does not encode its contents.
"""
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# A year, the conventional maximum. Only ever applied to a versioned URL.
IMMUTABLE = 'public, max-age=31536000, immutable'
REVALIDATE = 'no-cache'


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def end_headers(self):
        # self.path still carries the query string here; the base class strips it
        # only when resolving the file, which is why ?v= is still readable.
        versioned = '?v=' in self.path or '&v=' in self.path
        self.send_header('Cache-Control', IMMUTABLE if versioned else REVALIDATE)
        super().end_headers()

    def log_message(self, fmt, *args):
        # One line per request is noise when a page pulls sixty figures; keep
        # errors, drop the rest.
        code = args[1] if len(args) > 1 else ''
        if str(code).startswith(('4', '5')):
            super().log_message(fmt, *args)


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    # Threading matters here: a question with sixteen figures opens sixteen
    # connections, and the single-threaded default serves them one at a time.
    httpd = ThreadingHTTPServer(('', port), Handler)
    print('777Uni serving %s on http://localhost:%d/Home.dc.html' % (ROOT, port))
    print('  HTML revalidates every request; ?v= assets cache for a year.')
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print('\nstopped')


if __name__ == '__main__':
    main()
