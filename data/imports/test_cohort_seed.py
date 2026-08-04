#!/usr/bin/env python3
"""Does the cohort-size derivation recover a real denominator, and refuse a fake one?

    python data/imports/test_cohort_seed.py

This is the only real arithmetic in the seed pipeline, and both of its failure
modes are silent: inventing a denominator puts thin data on a student's screen,
and rejecting a good one throws away statistics we cannot recapture.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cohort_seed import cohort_bound, fits, seed_row   # noqa: E402

PASS = FAIL = 0


def ok(name, cond, got=None):
    global PASS, FAIL
    if cond:
        PASS += 1
        print('  ok   ' + name)
    else:
        FAIL += 1
        print('  FAIL ' + name + ('' if got is None else '  got: %r' % (got,)))


# ---- the bound is the SMALLEST consistent cohort ---------------------------
n, counts = cohort_bound([14.3, 28.6, 57.1])
ok('sevenths bound at 7', n == 7, n)
ok('  and the counts are 1/2/4', counts == [1, 2, 4], counts)
ok('  14 fits too, which is why this is a bound and not a recovery',
   fits([14.3, 28.6, 57.1], 14) == [2, 4, 8], fits([14.3, 28.6, 57.1], 14))

n, counts = cohort_bound([25.0, 25.0, 50.0])
ok('quarters bound at 4', n == 4, n)

# a real capture: mcq-5106, Cardiology
n, counts = cohort_bound([17.99, 71.01, 11.00])
ok('a real 3-option distribution is sized', n is not None, n)
ok('  the bound is a real cohort, not a handful', n >= 100, n)
ok('  its counts sum to n', sum(counts) == n)
ok('  and reproduce the percentages',
   all(abs(100.0 * c / n - p) < 0.05 for c, p in zip(counts, [17.99, 71.01, 11.00])))

# ---- refusing to trust an uninformative bound ------------------------------
n, _ = cohort_bound([100.0, 0.0, 0.0, 0.0, 0.0])
ok('100/0/0/0/0 bounds at 1 — true, and useless', n == 1, n)
n, _ = cohort_bound([50.0, 50.0])
ok('50/50 bounds at 2', n == 2, n)

# ---- rubbish in -------------------------------------------------------------
ok('a missing percentage -> unknown', cohort_bound([50.0, None])[0] is None)
ok('empty -> unknown', cohort_bound([])[0] is None)
n, _ = cohort_bound([10.0, 10.0])
ok('percentages that do not sum to 100 -> unknown', n is None, n)
n, _ = cohort_bound([33.33, 33.33, 33.33])
ok('  and 99.99 is close enough to 100 to be accepted', n is not None, n)

# ---- the parts must account for the whole ----------------------------------
ok('fits() rejects n=3 for 50/50 (counts would sum to 4, not 3)',
   fits([50.0, 50.0], 3) is None)
ok('fits() accepts n=2 for 50/50', fits([50.0, 50.0], 2) == [1, 1])

# ---- the row the loader will write -----------------------------------------
row = seed_row('mcq-5106', [
    {'percentage': 17.99, 'is_correct': False},
    {'percentage': 71.01, 'is_correct': True},
    {'percentage': 11.00, 'is_correct': False},
])
ok('seed_row sizes a real question', row is not None)
ok('  letters follow source order', row and row['correct_letter'] == 'B', row and row['correct_letter'])
ok('  correct_count is the correct option, not the biggest',
   row and row['correct_count'] == row['by_letter']['B'])
ok('  by_letter covers every option', row and sorted(row['by_letter']) == ['A', 'B', 'C'])
ok('  counts sum to n', row and sum(row['by_letter'].values()) == row['n'])

ok('a question with no correct option is not seeded',
   seed_row('x', [{'percentage': 50.0, 'is_correct': False},
                  {'percentage': 50.0, 'is_correct': False}]) is None)
ok('a question with two correct options is not seeded',
   seed_row('x', [{'percentage': 30.0, 'is_correct': True},
                  {'percentage': 20.0, 'is_correct': True},
                  {'percentage': 50.0, 'is_correct': False}]) is None)
ok('a question whose bound is below MIN_TRUSTED is not seeded',
   seed_row('x', [{'percentage': 100.0, 'is_correct': True},
                  {'percentage': 0.0, 'is_correct': False}]) is None)
ok('  nor is a genuine but tiny cohort of 7',
   seed_row('x', [{'percentage': 14.3, 'is_correct': True},
                  {'percentage': 28.6, 'is_correct': False},
                  {'percentage': 57.1, 'is_correct': False}]) is None)
ok('  and the threshold is what decides it, not the shape',
   seed_row('x', [{'percentage': 14.3, 'is_correct': True},
                  {'percentage': 28.6, 'is_correct': False},
                  {'percentage': 57.1, 'is_correct': False}],
            min_trusted=5) is not None)

print()
print('%d passed, %d failed' % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
