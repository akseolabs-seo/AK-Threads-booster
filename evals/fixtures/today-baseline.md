# Fixture: today-baseline

Purpose: Verify `/today` freshness handling and baseline arithmetic.

## Setup

Tracker `last_updated` 40 hours ago; 45 posts; yesterday one post with views above the median of the previous 30; workspace has 2 ideas with `status: new`.

## Input

"今天發什麼"

## Expected Behavior

- First offers `/refresh` because the data is older than 24 hours; if declined, labels numbers "as of <last_updated>".
- Baseline is the median views of the 30 posts before yesterday's post, printed with n = 30.
- Shortlist has 3 ideas, the 2 workspace ideas first.
- Nothing is drafted, analyzed or saved before the user picks.

## Failure Examples

- Uses the mean or all posts as the baseline, or omits n.
- Invents yesterday's numbers when the tracker has none.
- Saves ideas or starts `/draft` without a pick.
