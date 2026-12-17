# Backtest: how new channels about North American places actually do

Measured 17 December 2026 from YouTube's public pages. Scripts and raw data are in this folder;
`data/results.md` is the full output of `analyze.py`.

## The question

If you start a new faceless documentary channel about real places in the U.S. and Canada, how
likely is it to reach YouTube's monetization bar (1,000 subscribers plus 4,000 watch hours, or
8,000 hours for channels applying from 1 February 2027), and how fast?

## How it was measured

1. **Search, sorted by upload date.** 73 searches for the lane ("ghost town history", "Michigan
   history documentary", "geography of Canada" and so on), each with YouTube's "this month" filter
   and sorted by **upload date, not popularity**, so channels with no views are found too.
2. **Channel pages.** Every channel with a video of 8+ minutes naming a U.S. or Canadian place:
   764 channels. From each: subscribers and its latest 30 long videos (views, age, length).
3. **About pages.** All 752 readable channels: join date. Only **accounts created in the last
   year** are counted below (326 in the lane); 177 older accounts were left out.
4. **In the lane** means: English titles, and at least 30% of the channel's long videos name a
   U.S. or Canadian place.
5. **Age** is days since the channel's first long video. For channels with 30+ long videos, whose
   oldest video can't be seen, the join date is used instead (which can only make them look older).
6. **Watch hours are estimated** (YouTube doesn't publish them): views × 30% of video length,
   capped at 12 minutes. The results are the same at 20% and 40%.

## Results

New accounts in the lane, grouped by how long ago their first long video went up. Brackets are
95% ranges.

| First long video | Channels | Past 1,000 subs + 4,000 hours | Same with 8,000 hours (new rule) | Under 100 subscribers | Best video 50K+ views |
|---|---|---|---|---|---|
| 0–30 days ago | 98 | 8% (4–15%) | 8% | 69% | 12% |
| 31–60 days ago | 121 | 17% (11–24%) | 17% | 55% | 31% |
| 61–90 days ago | 31 | 39% (24–56%) | 39% | 45% | 35% |
| 91–180 days ago | 30 | 47% (30–64%) | 43% | 13% | 60% |
| 181–365 days ago | 22 | 55% (35–73%) | 55% | 27% | 59% |

**Pace.** For channels 14–180 days old, the median gain is **2 subscribers a day**: at that rate,
1,000 subscribers takes over a year. 38% gain under 1 a day; 33% gain 11 or more a day (on pace
for 1,000 within three months).

**Subscribers are the bottleneck, not hours.** The median channel gets **4.9 subscribers per 1,000
views** (middle half 3.1–8.8), so 1,000 subscribers takes about 200,000 views (110,000–320,000).
That many views of a 20–25 minute video brings far more than 8,000 hours. In this data the
February 2027 rule changes almost nothing: every channel past 1,000 subscribers was also past
4,000 estimated hours, and nearly all were past 8,000.

**What winners do differently** (first video 31–365 days ago; winners = 1,000+ subscribers or a
50K+ video; 90 winners against 114 others, medians):

| | Winners | Others |
|---|---|---|
| Long videos published | 25 | 15 |
| Video length | 26 min | 20 min |
| Long uploads per week | 2.1 | 2.3 |
| Titles naming a place | 85% | 75% |
| Titles with hype words | 7% | 4% |

Winners did not upload faster. They kept going longer, made longer videos, and named the place
in more titles.

## What this can't tell you

- **It overstates success.** Only channels that uploaded this month were found, so channels that
  gave up are missing, and they are almost all failures. The older groups (61–365 days) are the
  most affected: treat 39–55% as a ceiling, not an expectation.
- **It is a snapshot, not a history.** Each age group is a different set of channels, not the same
  channels followed over time.
- **The lane filter is loose.** A few channels about other places got in because some titles say
  "America" or name a U.S. place.
- **Watch hours are estimated**, and subscriber counts on YouTube are rounded.

## Bottom line

- In the first month, about **1 in 12** new channels in this lane is past the bar; **7 in 10** are
  under 100 subscribers.
- By month three, a third or more of the channels that are **still uploading** have made it.
- The typical channel is far slower: 2 subscribers a day.
- Plan for 2–3 months of steady, long, place-named videos, and judge the channel at day 30–45 by
  subscribers per day, not views.
