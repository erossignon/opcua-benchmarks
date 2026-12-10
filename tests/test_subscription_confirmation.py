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

"""The confirmation of a marginal capacity: when it runs, and what it does to the result."""

from subscription.search import (
    CONFIRM_BELOW,
    MIN_PROGRESS,
    apply_confirmation,
    capacity,
    needs_confirmation,
)


def searched(start, saturation, maximum=65536):
    """The result the adaptive search produces for a server that saturates above a count."""
    return capacity(start, maximum, lambda items: items <= saturation)


def test_unambiguous_result_is_not_confirmed():
    known = {1024: 1.0, 2048: 0.9995}
    result = dict(passing_items=2048, failing_items=4096, at_least=False)
    assert not needs_confirmation(result, known)


def test_marginal_result_is_confirmed():
    known = {1024: 1.0, 2048: 0.9920}
    result = dict(passing_items=2048, failing_items=4096, at_least=False)
    assert needs_confirmation(result, known)


def test_a_result_at_the_threshold_is_not_marginal():
    known = {2048: CONFIRM_BELOW}
    assert not needs_confirmation(dict(passing_items=2048), known)


def test_no_passing_count_needs_no_confirmation():
    assert not needs_confirmation(dict(passing_items=0), {128: 0.5})
    assert not needs_confirmation(dict(passing_items=None), {})


def test_an_unknown_count_is_not_confirmed():
    assert not needs_confirmation(dict(passing_items=2048), {1024: 1.0})


def test_passing_repeats_keep_the_count():
    known = {1024: 1.0, 2048: 0.9920}
    result = dict(passing_items=2048, failing_items=4096, at_least=False)
    out = apply_confirmation(result, known, [0.9910, 0.9930])
    assert out["passing_items"] == 2048
    assert out["failing_items"] == 4096
    assert out["confirmation"]["confirmed"]
    assert out["confirmation"]["repeats"] == [0.9910, 0.9930]
    assert out["confirmation"]["first_fraction"] == 0.9920


def test_one_failing_repeat_falls_back_to_the_next_passing_count():
    known = {1024: 1.0, 2048: 0.9920}
    result = dict(passing_items=2048, failing_items=4096, at_least=True)
    out = apply_confirmation(result, known, [0.9910, 0.9850])
    assert out["passing_items"] == 1024
    assert out["failing_items"] == 2048
    assert out["at_least"] is False
    assert not out["confirmation"]["confirmed"]
    assert out["confirmation"]["items"] == 2048


def test_fallback_reaches_zero_when_nothing_lower_passed():
    known = {2048: 0.9920}
    result = dict(passing_items=2048, failing_items=None, at_least=False)
    out = apply_confirmation(result, known, [0.5])
    assert out["passing_items"] == 0
    assert out["failing_items"] == 2048


def test_an_interrupted_confirmation_leaves_the_result_alone():
    known = {1024: 1.0, 2048: 0.9920}
    result = dict(passing_items=2048, failing_items=4096, at_least=False)
    out = apply_confirmation(result, known, [], error=TimeoutError("setup timed out"))
    assert out["passing_items"] == 2048
    assert not out["confirmation"]["confirmed"]
    assert "setup timed out" in out["confirmation"]["error"]


def test_no_repeats_without_an_error_is_not_a_confirmation():
    known = {2048: 0.9920}
    out = apply_confirmation(dict(passing_items=2048, failing_items=None, at_least=False), known, [])
    assert not out["confirmation"]["confirmed"]
    assert out["passing_items"] == 0


def test_the_searched_result_is_unchanged_when_confirmation_passes():
    result = searched(128, 512)
    known = {128: 1.0, 256: 1.0, 512: 0.9920, 544: 0.80, 1024: 0.80}
    assert result["passing_items"] == 512
    assert needs_confirmation(result, known)
    out = apply_confirmation(result, known, [0.9950, 0.9910])
    assert out["passing_items"] == result["passing_items"]
    assert out["tested_items"] == result["tested_items"]
