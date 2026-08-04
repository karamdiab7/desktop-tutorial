#!/usr/bin/env python3
"""Turn MCQology's answer percentages into counts, or refuse to.

The capture gives each option a `percentage` — the share of people who picked
it — and no cohort size. A percentage without a denominator cannot be blended
with our own students' answers, and cannot be size-checked: "33% got this right"
is a fact about a hundred people or about three, and only one of those is worth
showing anyone.

A DENOMINATOR IS PARTLY RECOVERABLE, because the percentages are rounded counts.
14.3 / 28.6 / 57.1 are sevenths, so a cohort of 7 could have produced them.

But only partly, and the limit is the whole design here: **every multiple of a
fitting denominator also fits.** Sevenths are also fourteenths (2/14, 4/14,
8/14). So there is no such thing as recovering n exactly — the honest result is
a LOWER BOUND: "at least this many people answered".

That is enough, because of how it is used. The bound is used as the seed's
weight when it is summed with our own students' answers, and understating a
weight is the safe direction: a seed of at least 164 people is treated as 164,
never as more. And a bound below `MIN_TRUSTED` is refused outright, which is
what disposes of the genuinely uninformative cases — `100/0/0/0/0` bounds at 1,
`50/50` bounds at 2, and neither tells us anything about the real cohort.

Used by load_cohort_seed.py. Pure arithmetic, no I/O, so it can be tested.
"""

# Below this the bound carries no useful information — 100/0/0/0/0 fits a single
# person, and so does a thousand. Matches cohort_min_n() in migration 0043, which
# is the same idea applied to the blended total.
MIN_TRUSTED = 10

# Float noise only. The real tolerance is derived per value — see _tolerance.
EPSILON = 1e-9

# Stop looking past this. MCQology cohorts top out around 355; a distribution
# needing a larger denominator is not one we should be inferring from.
MAX_N = 2000


def _tolerance(p):
    """How far a true percentage may sit from the rounded one we were given.

    Half of the last decimal place SHOWN, which is the only thing rounding
    guarantees. This has to follow the value rather than be a constant: 4/14 is
    28.571%, the capture says "28.6", and those differ by 0.029 — so a fixed
    0.02 tolerance rejects a denominator that is perfectly consistent with the
    data, and the bound comes out wrong in the direction that loses statistics.
    """
    text = repr(float(p))
    decimals = len(text.split('.')[1].rstrip('0')) if '.' in text else 0
    return 0.5 * (10.0 ** -decimals) + EPSILON


def fits(percentages, n):
    """Could a cohort of exactly n have produced these rounded percentages?

    -> the counts, or None.
    """
    counts = []
    for p in percentages:
        k = round(p * n / 100.0)
        if abs(p - 100.0 * k / n) > _tolerance(p):
            return None
        counts.append(k)
    # The parts must account for the whole. Without this, n=3 "fits" 50/50 by
    # rounding both to 2 and nobody notices the total is 4.
    if sum(counts) != n:
        return None
    return counts


def cohort_bound(percentages, max_n=MAX_N):
    """Smallest cohort consistent with these percentages -> (n, counts).

    A LOWER BOUND, not the true size: every multiple of n fits too. Returns
    (None, None) when nothing fits or the input is not a distribution.
    """
    if not percentages or any(p is None for p in percentages):
        return None, None
    # a distribution has to add up before any of this is worth doing
    if not (97.0 <= sum(percentages) <= 103.0):
        return None, None
    for n in range(1, max_n + 1):
        counts = fits(percentages, n)
        if counts is not None:
            return n, counts
    return None, None


def seed_row(question_id, options, min_trusted=MIN_TRUSTED):
    """One capture question -> the seed row, or None if it cannot be trusted.

    `options` is the raw list from the capture, in source order, each with
    `percentage` and `is_correct`. Source order is what the converter turns into
    A/B/C/D/E, so the counts are keyed by letter here and stay aligned with the
    choices a student actually sees.
    """
    if not options:
        return None
    n, counts = cohort_bound([o.get('percentage') for o in options])
    if n is None or n < min_trusted:
        return None

    letters = [chr(ord('A') + i) for i in range(len(options))]
    correct_ix = [i for i, o in enumerate(options) if o.get('is_correct')]
    if len(correct_ix) != 1:
        return None          # no key, or more than one: not a usable seed
    return {
        'question_id': question_id,
        'n': n,
        'correct_count': counts[correct_ix[0]],
        'correct_letter': letters[correct_ix[0]],
        'by_letter': dict(zip(letters, counts)),
    }
