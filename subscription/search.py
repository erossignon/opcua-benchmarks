# SPDX-License-Identifier: AGPL-3.0-or-later
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
#
#    Copyright 2026 (c) o6 Automation GmbH (Author: Daniel Opitz)

"""A bounded search with one observation per count, and a confirmation of a marginal result."""

MIN_PROGRESS = 0.99
LINEAR_STOP_PROGRESS = 0.5
# A result at or above this fraction is unambiguous and keeps its single observation, so an
# unambiguous capacity reports the same number as before confirmation existed. Below it the
# verdict is close enough to MIN_PROGRESS to change between repeats of the same measurement:
# plain node-opcua at 11264 items reported 0.9500 and 0.9980 in two runs three hours apart on
# the same runner and the same code. See docs/capacity-noise.md.
CONFIRM_BELOW = 0.999
# Extra observations of the accepted count, so a confirmed capacity rests on three in all.
CONFIRM_REPEATS = 2


def needs_confirmation(result, known):
    """True when the accepted count sits close enough to the bar that a repeat can change it."""
    items = result.get("passing_items") or 0
    if items < 1:
        return False
    fraction = known.get(items)
    return fraction is not None and fraction < CONFIRM_BELOW


def apply_confirmation(result, known, repeats, *, error=None):
    """Fold repeat fractions of the accepted count into the result.

    Every repeat must reach MIN_PROGRESS. When one does not, the count is not the capacity, and
    the result falls back to the next lower count that passed. That lower count keeps its single
    observation, so it is confirmed only in the weaker sense of having passed once.
    """
    items = result["passing_items"]
    repeats = list(repeats)
    confirmed = bool(repeats) and all(fraction >= MIN_PROGRESS for fraction in repeats)
    confirmation = dict(
        items=items,
        repeats=repeats,
        requested_repeats=CONFIRM_REPEATS,
        confirmed=confirmed,
        confirm_below=CONFIRM_BELOW,
        first_fraction=known.get(items),
    )
    if error is not None:
        confirmation.update(confirmed=False, error=str(error))
    out = dict(result, confirmation=confirmation)
    if confirmed or error is not None:
        # An interrupted confirmation leaves the searched result alone and says so.
        return out
    lower = max((count for count, fraction in known.items() if fraction >= MIN_PROGRESS and count < items), default=0)
    out.update(passing_items=lower, failing_items=items, at_least=False)
    return out


def capacity(start, maximum, probe, *, known=None):
    """Double/halve to bracket, then narrow to 10% or one item."""
    if not 1 <= start <= maximum:
        raise ValueError("Expected 1 <= items_start <= items_max")
    tested = {count: passed for count, passed in (known or {}).items() if 1 <= count <= maximum}
    passing = [count for count, passed in tested.items() if passed]
    if passing:
        start = max(passing)
    else:
        start = min([start] + list(tested))
    failed_above = [count for count, passed in tested.items() if not passed and count >= start]
    ceiling = min([maximum] + failed_above)

    def passes(items):
        if items not in tested:
            tested[items] = bool(probe(items))
        return tested[items]

    lower, upper = 0, None
    count = start
    if passes(count):
        lower = count
        while lower < ceiling:
            count = min(ceiling, lower * 2)
            if not passes(count):
                upper = count
                break
            lower = count
    else:
        upper = count
        while count > 1:
            count = max(1, count // 2)
            if passes(count):
                lower = count
                break
            upper = count
    while lower and upper is not None and upper - lower > max(1, lower // 10):
        count = (lower + upper) // 2
        if passes(count):
            lower = count
        else:
            upper = count
    return dict(
        passing_items=lower,
        failing_items=upper,
        at_least=lower == maximum,
        tested_items=list(tested),
        minimum_progress=MIN_PROGRESS,
    )


def linear_capacity(maximum, probe, *, known=None):
    """Double from one to the maximum, stopping below 50% worst-item progress."""
    if maximum < 1:
        raise ValueError("Expected items_max >= 1")
    tested = {count: progress for count, progress in (known or {}).items() if 1 <= count <= maximum}
    # A saved stop at a previous, non-power-of-two maximum remains terminal.
    ceiling = min([maximum] + [count for count, progress in tested.items() if progress < LINEAR_STOP_PROGRESS])
    count = 1
    while True:
        if count not in tested:
            tested[count] = probe(count)
        if tested[count] < LINEAR_STOP_PROGRESS or count == ceiling:
            break
        count = min(count * 2, ceiling)
    lower = max((count for count, progress in tested.items() if progress >= MIN_PROGRESS), default=0)
    upper = min((count for count, progress in tested.items() if progress < MIN_PROGRESS and count > lower), default=None)
    return dict(
        passing_items=lower,
        failing_items=upper,
        at_least=lower == maximum,
        tested_items=list(tested),
        minimum_progress=MIN_PROGRESS,
    )
