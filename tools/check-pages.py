#!/usr/bin/env python3
"""Static sanity check for the .dc.html pages.

Catches the mistakes that are easy to make when hand-editing these files and
that only surface as a blank/《renderVals(): x is not defined》 card in the
browser:

  1. unbalanced sc-if / sc-for / div / x-import in the template
  2. an sc-if whose region wraps an unbalanced set of elements (a misplaced
     </sc-if> silently swallows or orphans markup)
  3. unbalanced brackets in the x-dc script (real lexer: strings, template
     literals and comments are understood, so an apostrophe in a comment
     does not produce a false alarm)
  4. a {{ binding }} the script never produces
  5. this.foo() with no such method
  6. a state alias used in a method that never declared it — e.g. writing
     `s.err` inside a renderVals() whose local is `st` (this exact bug shipped
     once; it renders the whole page as an error card)
  7. a SCREAMING_CASE class constant read under a name that does not exist
  8. spacing off the 8/16/24/32 scale, on pages that declare it, and the card
     drop shadow on page furniture that has opted into the scale
  9. a page that writes a cache-backed table without calling
     RecallProgress.changed(), which leaves every other page showing a stale
     number (tools/page-map.py knows the relationships)

Usage:  python tools/check-pages.py [page.dc.html ...]     (default: all)
Exit code 1 if anything is wrong, so it can gate a commit.
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# A '/' starts a regex only where a value may begin. After an identifier,
# number, ')' or ']' it is division. Getting this wrong either way is loud:
# /!\[([^\]]*)\]\(([^)]+)\)/ counts as six unbalanced brackets if it is read
# as code, which is what made this checker fail on every page that parses a
# figure marker.
REGEX_AFTER_CHAR = set('(,=:[!&|?{};+-*%~^<>')
REGEX_AFTER_WORD = {'return', 'typeof', 'case', 'in', 'of', 'new', 'delete',
                    'void', 'do', 'else', 'yield', 'await'}
_IDENT = re.compile(r'[A-Za-z0-9_$]')


def _skip_regex(src, i, n):
    """i points at the opening '/'. -> index just past the literal and flags."""
    i += 1
    in_class = False
    while i < n:
        c = src[i]
        if c == '\\':
            i += 2
            continue
        if c == '\n':          # unterminated: not a regex after all
            return None
        if c == '[':
            in_class = True
        elif c == ']':
            in_class = False
        elif c == '/' and not in_class:
            i += 1
            break
        i += 1
    while i < n and src[i].isalpha():   # flags
        i += 1
    return i


def lex_brackets(src):
    """Bracket balance with correct string/comment/regex handling. -> problems."""
    i, n, line = 0, len(src), 1
    stack, problems, state = [], [], None
    prev, word = '', ''     # last significant char, and the identifier before it
    while i < n:
        ch = src[i]
        nxt = src[i + 1] if i + 1 < n else ''
        if ch == '\n':
            line += 1
            if state == '//':
                state = None
            i += 1
            continue
        if state in ("'", '"', '`'):
            if ch == '\\':
                i += 2
                continue
            if ch == state:
                state = None
            i += 1
            continue
        if state == '//':
            i += 1
            continue
        if state == '/*':
            if ch == '*' and nxt == '/':
                state = None
                i += 2
                continue
            i += 1
            continue
        if ch == '/' and nxt == '/':
            state = '//'
            i += 2
            continue
        if ch == '/' and nxt == '*':
            state = '/*'
            i += 2
            continue
        if ch in ('"', "'", '`'):
            state = ch
            prev, word = ch, ''
            i += 1
            continue
        if ch == '/' and (prev in REGEX_AFTER_CHAR or prev == '' or word in REGEX_AFTER_WORD):
            j = _skip_regex(src, i, n)
            if j is not None:
                line += src.count('\n', i, j)
                i = j
                prev, word = 'r', ''     # a regex is a value, like an identifier
                continue
        if ch.isspace():
            i += 1
            continue
        if _IDENT.match(ch):
            word += ch
        else:
            word = ''
        prev = ch
        if ch in '({[':
            stack.append((ch, line))
        elif ch in ')}]':
            want = {')': '(', '}': '{', ']': '['}[ch]
            if not stack:
                problems.append(f'line {line}: stray {ch}')
            elif stack[-1][0] != want:
                problems.append(f'line {line}: {ch} closes {stack[-1][0]} from line {stack[-1][1]}')
                stack.pop()
            else:
                stack.pop()
        i += 1
    problems += [f'line {ln}: unclosed {c}' for c, ln in stack]
    return problems


def method_bodies(src):
    """Yield (name, body) for each top-level class method, by brace matching."""
    for m in re.finditer(r'^  (?:async\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*\([^)]*\)\s*\{', src, re.M):
        name, start = m.group(1), m.end() - 1
        depth, i, state = 0, start, None
        while i < len(src):
            ch, nxt = src[i], src[i + 1] if i + 1 < len(src) else ''
            if state in ("'", '"', '`'):
                if ch == '\\':
                    i += 2
                    continue
                if ch == state:
                    state = None
            elif state == '//':
                if ch == '\n':
                    state = None
            elif state == '/*':
                if ch == '*' and nxt == '/':
                    state = None
                    i += 2
                    continue
            elif ch == '/' and nxt == '//'[0] and nxt == '/':
                state = '//'
            elif ch == '/' and nxt == '*':
                state = '/*'
            elif ch in ('"', "'", '`'):
                state = ch
            elif ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    yield name, src[start:i + 1]
                    break
            i += 1


def check(page):
    problems = []
    html = open(page, encoding='utf-8').read()
    m = re.search(r'<script type="text/x-dc"[^>]*>([\s\S]*?)</script>', html)
    if not m:
        return [f'{page}: no x-dc script block']
    tpl = html[:m.start()].split('</x-dc>')[0]
    src = m.group(1)
    rel = os.path.basename(page)

    # 1. template tag balance
    for t in ('sc-if', 'sc-for', 'div', 'x-import'):
        o = len(re.findall('<' + t + r'[\s>]', tpl))
        c = tpl.count('</' + t + '>')
        if o != c:
            problems.append(f'{rel}: <{t}> unbalanced ({o} open / {c} close)')

    # 2. each sc-if region wraps balanced elements
    lines = tpl.split('\n')
    for i, line in enumerate(lines):
        if not re.search(r'<sc-if[\s>]', line):
            continue
        depth, end = 0, None
        for j in range(i, len(lines)):
            depth += len(re.findall(r'<sc-if[\s>]', lines[j]))
            depth -= lines[j].count('</sc-if>')
            if depth == 0:
                end = j
                break
        if end is None:
            problems.append(f'{rel}:{i+1}: sc-if never closed')
            continue
        region = '\n'.join(lines[i + 1:end])
        for t in ('div', 'x-import'):
            o = len(re.findall('<' + t + r'[\s>]', region))
            c = region.count('</' + t + '>')
            if o != c:
                problems.append(f'{rel}:{i+1}: sc-if region unbalanced <{t}> ({o}/{c})')

    # 3. script brackets
    problems += [f'{rel}: script {p}' for p in lex_brackets(src)]

    # 4. bindings exist (sc-for/sc-if loop vars are template-local)
    loopvars = set(re.findall(r'<sc-(?:for|if)[^>]*\bas="([A-Za-z_][A-Za-z0-9_]*)"', tpl))
    literals = {'true', 'false', 'null', 'undefined'}
    for b in sorted(set(re.findall(r'\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}', tpl)) - loopvars - literals):
        if not re.search(r'\b' + re.escape(b) + r'\b', src):
            problems.append(f'{rel}: template binds "{b}" but the script never produces it')

    # 5. this.foo() resolves
    # `static` counts: a static method is reachable as this.foo() from another
    # static, and as this.constructor.foo() from an instance. Missing the prefix
    # made the checker report a correctly-defined method as absent.
    defined = set(re.findall(r'^\s{2}(?:static\s+)?(?:async\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*[\(=]', src, re.M))
    for fn in sorted(set(re.findall(r'this\.([A-Za-z_][A-Za-z0-9_]*)\s*\(', src))
                     - defined - {'setState', 'forceUpdate', 'render'}):
        problems.append(f'{rel}: calls this.{fn}() but no such method is defined')

    # 5b. this.CONSTANT resolves too. Check 5 only covers calls, so reading a
    #     class constant by the wrong name — this.POOLS where the field is
    #     POOL_DEFS — sailed through and threw at runtime instead. Scoped to
    #     SCREAMING_CASE, which is what these constants are named and which
    #     keeps ordinary properties (this.state, refs) out of it.
    for const in sorted(set(re.findall(r'this\.([A-Z][A-Z0-9_]{2,})\b', src)) - defined):
        problems.append(f'{rel}: reads this.{const} but no such constant is defined')

    # 6. a method must dereference state through the alias it actually bound to
    #    this.state. Writing `s.err` in a renderVals() whose local is `st`
    #    throws "s is not defined" and renders the page as one error card.
    #    (An inner callback param can also be named `s`, which is why this
    #    compares against the bound alias rather than merely "is it declared".)
    STATE_PROPS = r'(?:err|retrying|hasData|loading|signedIn)'
    for name, body in method_bodies(src):
        bound = set(re.findall(r'\b(?:const|let|var)\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*this\.state\b', body))
        if not bound:
            continue
        for alias in ({'s', 'st'} - bound):
            if re.search(r'(?<![\w.$])' + alias + r'\.' + STATE_PROPS + r'\b', body):
                problems.append(
                    f'{rel}: {name}() reads "{alias}.<state>" but this.state is bound to '
                    f'"{"/".join(sorted(bound))}" here — {alias} is not the state alias')

    # 7. the spacing scale, on pages that opt into it
    #    Declaring --s1..--s4 is a page saying "my layout is built on this
    #    scale". The runner had fourteen different paddings and gaps in it,
    #    which is the reason nothing lined up with anything; this is what stops
    #    a fifteenth from arriving next month. Opting in also means giving up
    #    the card drop shadow: shadow is for things ON TOP of the page.
    st = re.search(r'<style>([\s\S]*?)</style>', html)
    if st and '--s1:' in st.group(1):
        css = re.sub(r'/\*[\s\S]*?\*/', '', st.group(1))
        for sel, body in re.findall(r'([^{}]+)\{([^{}]*)\}', css):
            sel = sel.strip()
            if not sel.startswith('.q'):
                continue
            for prop, val in re.findall(r'\b(padding|margin|gap|row-gap|column-gap)\s*:\s*([^;]+)', body):
                for tok in val.split():
                    if tok in ('0', 'auto') or tok.startswith('var(--s'):
                        continue
                    problems.append(
                        f'{rel}: {sel} sets {prop}:{tok} — the scale is 0 or var(--s1..--s4)')
        # The card shadow is "…22) 3px 5px 30px". The drawer's is "-3px 5px 30px"
        # — same blur, thrown leftward from a panel that really is over the page,
        # which is exactly the use this rule is protecting.
        if re.search(r'(?<!-)\b3px 5px 30px', html):
            problems.append(
                f'{rel}: still uses the card drop shadow — page furniture on the '
                f'scale is a hairline, shadow is reserved for overlays')
    return problems


def coupling_problems():
    """Cross-page coupling, from tools/page-map.py.

    Check 1-8 read one file at a time, and the bugs that cost the most this week
    were not in one file: a page changed something another page depended on. The
    map knows the relationships, so it gets to fail the build too.
    """
    try:
        sys.path.insert(0, os.path.join(ROOT, 'tools'))
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            'page_map', os.path.join(ROOT, 'tools', 'page-map.py'))
        pm = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pm)
        tables, _stores, _helps, changed = pm.build()
        return pm.problems(tables, changed)
    except Exception as exc:
        return ['page-map could not run: %s' % exc]


def main():
    pages = sys.argv[1:] or sorted(glob.glob(os.path.join(ROOT, '*.dc.html')))
    allp = []
    for p in pages:
        allp += check(p)
    if not sys.argv[1:]:            # only on a full run; a single page has no map
        allp += coupling_problems()
    if allp:
        print('FAIL')
        for p in allp:
            print('  ' + p)
        return 1
    print(f'OK — {len(pages)} pages pass all 9 checks')
    return 0


if __name__ == '__main__':
    sys.exit(main())
