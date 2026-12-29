# Bad smog in Delhi: when should building work stop, and when can it go on?

I live in Ghaziabad, next to Delhi. When the air gets "Severe" here (an AQI above 400 in Delhi),
the dusty building work in the whole region has to stop: digging, bricklaying, plastering and so
on. In the winter of 2025-26 there were three of these bans, together 41 days. The AQI of Delhi was
above 400 on 10 days, all of them during a ban or on the day one started.

Many building workers are paid by the day. In a survey of 3,196 of them, 66% said that their
family can't live for more than a week without work. So the dates of a ban matter to them.

This model goes to one real evening, 12 December 2025. The first ban is over, the AQI is 349 and
rising. There it makes copies of the city and tries another rule in each copy.

![The AQI and the bans of last winter, and the days with a ban for three rules](paths.png)

## What comes out

Means of 400 futures, from 12 December to 20 February. Nobody knows how much a ban helps, so each
future has its own guess, between 0% and 20% less smog if the ban lasts. I tried to measure it, see
[below](#do-the-bans-lower-the-smog).

| Ban when the AQI is | Until it is | Days with a ban | Severe days | Less smog in total | Workers in debt at the end |
| --- | --- | --- | --- | --- | --- |
| never | | 0 | 5.6 | | 10% (0% to 43%) |
| above 400 | 300 | 15.0 | 4.3 | 3.1% | 21% (0% to 60%) |
| above 350 | 300 | 25.5 | 3.7 | 4.9% | 28% (0% to 65%) |
| above 370 | 370 | 9.7 | 4.4 | 2.3% | 17% (0% to 56%) |
| above 400, all workers are paid | 300 | 15.0 | 4.3 | 3.1% | 6% (0% to 37%) |

**Start a bit earlier and stop sooner.** With 370 for both, there are a third fewer days with a
ban than with 400 and 300, and nearly the same number of Severe days. I found this rule by trying
a few, so I tested it again on other futures: four different winters, three evenings to split, and
four guesses for the ban. It always needed 20% to 38% fewer days. It isn't better at everything,
because the smog of the whole winter goes down less.

**The debts are mostly a guess.** More days with a ban always means more debt, that is built in.
How much depends on what a family has left on a normal day, and on how much work goes on during a
ban. I don't have good numbers for these two. The savings matter much less.

## Should the city pay from the start, or wait?

In the last row of the table the city pays every worker during a ban, from 12 December on. But in
many futures only a few workers get into debt. So `pathways.py` starts without this and looks at
the workers each evening. Once 20% are in debt, the city starts to pay everyone. The idea comes
from [adaptive pathways](https://research.utwente.nl/en/publications/dynamic-adaptive-policy-pathways-a-new-method-for-crafting-robust/):
watch one number, and change the plan when it gets too high.

| Pay everyone during a ban | Extra paid days per 100 workers | In debt at the end |
| --- | --- | --- |
| never | 0 | 21% |
| from 12 December | 1,205 | 6% |
| from 27 December | 776 | 10% |
| once 20% are in debt | 663 | 7% |

About 20 of the 100 workers are registered and get paid in all four plans, so that isn't counted.

Waiting for the 20% costs about half as much as paying from the start, and helps nearly as much.
It also costs less than starting on a fixed later date, and helps more. The reason is that 169 of
the 400 futures never reach 20%. In 157 it's that many on the first evening already, and in the
other 74 it happens later, up to 1 February.

I tried it with other futures, evenings, rules for the ban and guesses for the money. The share in debt
was at most one point higher than with paying from the start. If wages are low or there's no work
at all during a ban, it saves almost nothing, because then the money is needed in most futures.

In reality nobody counts the debts every evening, so the city would have to ask some workers.

## Do the bans lower the smog?

I can't see it in the data. `bans.py` compares Delhi with 26 cities outside the region, over four
winters with 16 bans. On the 157 days with a ban, Delhi has 4.5% more PM2.5 than the day before and
these cities explain.

That doesn't mean that a ban makes it worse. Bans start when more smog is coming. So I pretended
that the 26 cities had such bans too, and took away a share of their smog that I know:

| A ban that lasts takes away | The comparison says | As high as Delhi in |
| --- | --- | --- |
| 0% | +4.7% | 47% of the tries |
| 10% | +0.2% | 16% |
| 20% | -5.3% | 6% |
| 30% | -11.9% | 2% |

So Delhi looks like a city where the bans do little or nothing. But 10% less smog could easily hide
in this data, and even 20% isn't ruled out. That's why I kept the guess of 0% to 20%.

This doesn't depend on one part of the country. I left out the cities of Punjab, Rajasthan, Bihar
and the two halves of Uttar Pradesh in turn, and with 20% it was still at most 10% of the tries.

**And the coarse dust?** Dust from building is mostly coarser than PM2.5. So `dust.py` does the same
for PM10 without its PM2.5, with 59 stations in and near Delhi, 28 towns outside the region, and
the four bans since November 2025. The weather that traps smog also traps dust, so it compares days
with the same PM2.5. On days with a ban, Delhi has 3.9% less coarse dust:

| A ban takes away | The comparison says | As high as Delhi in |
| --- | --- | --- |
| 0% | -0.6% | 68% of the tries |
| 10% | -5.8% | 42% |
| 20% | -12.2% | 18% |
| 30% | -17.7% | 8% |

So there is no clear effect here either. This one is weaker, because four bans are few. Without the
ban of December 2025 it's 0.8% less, and without the one of November 2025 it's 6.6% less.

All of this is about what a ban adds to the earlier stages, the way it was really followed, and
about the air of the whole city. Right next to a building site it can be different.

## Why copy the city while it's running?

The question is about this evening: the smog of that day, and workers who already had 15 days of a
ban. From there on nobody knows the weather, so each rule needs many futures.

Every rule gets the same 400 futures. Otherwise you compare the luck and not the rules. This is
known as [common random numbers](https://arxiv.org/abs/2409.02086). Here the same seed is enough,
because each worker draws one random number per day, whatever the rule is. In most models that is
not the case.

You don't need the copies for this. Running the model again from the start with the same seed
gives exactly the same, and in a small model like this one it's also fast. Copying is simpler.

## Can you trust it?

- **The smog: partly.** It follows from the day before and the weather, with a formula fitted on
  four winters. With only the weather of the fifth one, 2025-26, the AQI is 38 points off on
  average (correlation 0.81). Always guessing the usual AQI is 68 points off. But it makes too many
  Severe days for that winter, 17 on average and not 10.
- **The effect of a ban: no.** Anything from 0% to about 20% fits, see above.
- **The workers: not yet.** The survey was done in the lockdown of 2020. In the model nobody has a
  loan at the start or goes back to their village.
- **It says nothing about health.** Smog makes people ill, also the workers. So this doesn't show
  that a ban is wrong. It also stops older cars, and that is only in the guess of 0% to 20%.
- **The real decision also uses a forecast.** My rules only look at the AQI of today.

## Where the numbers come from

| What | Value | Source |
| --- | --- | --- |
| AQI of each day | `days.csv` | [CPCB bulletins](https://cpcb.nic.in/AQI_Bulletin.php), collected by [UrbanEmissions.info](https://github.com/urbanemissions-info/AQI_bulletins) |
| Weather | see `fit.py` | ERA5, from [Open-Meteo](https://open-meteo.com/) (CC BY 4.0) |
| Days with a ban | 11 to 26 Nov, 13 Dec to 2 Jan, 16 to 22 Jan | Government releases of [26 November](https://pib.gov.in/PressReleasePage.aspx?PRID=2195000), [2 January](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2210942) and [22 January](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2217354) |
| Other bans | see `bans.py` and `dust.py` | Orders of the CAQM, news reports ([November 2026](https://www.businesstoday.in/india/story/delhi-ncr-grap-stage-iii-restrictions-lifted-as-aqi-improves-to-204-567959-2026-11-17)) and government releases of [October](https://pib.gov.in/PressReleasePage.aspx?PRID=1871831) and [November 2022](https://pib.gov.in/PressReleasePage.aspx?PRID=1875931), [4](https://pib.gov.in/PressReleasePage.aspx?PRID=1888639) and [15 January 2023](https://pib.gov.in/PressReleasePage.aspx?PRID=1891419), [November 2023](https://pib.gov.in/PressReleasePage.aspx?PRID=1980482), [January 2024](https://pib.gov.in/PressReleasePage.aspx?PRID=1992177), [January](https://pib.gov.in/PressReleasePage.aspx?PRID=2093555) and [February 2025](https://pib.gov.in/PressReleasePage.aspx?PRID=2099259). For 30 December 2022 and 17 January 2025 I found no order. A day earlier or later gives +4.3% to +4.9% and not +4.5%. |
| PM10 and PM2.5 of each hour | `dust.csv`, means of a day | CPCB and state boards, from the archive of [OpenAQ](https://docs.openaq.org/aws/about) |
| Savings | 66% a week or less, 22% a month | [Jan Sahas, 2020](https://respect.international/wp-content/uploads/2020/07/voices-of-the-invisable-citizen-.pdf), page 14 |
| Registered workers | 2.6 of 13 lakh | [The Tribune](https://www.tribuneindia.com/news/delhi/dead-helpline-defunct-portal-how-construction-workers-locked-out-of-welfare-plans/) |
| Pay during a ban | 10,000 rupees for 16 days, 88% of the minimum wage | [Business Standard](https://www.business-standard.com/india-news/delhi-govt-10-000-workers-hit-grap-curbs-kapil-mishra-125121700504_1.html) |
| Interest | 5% a month | what one mason pays, in a [news report](https://khanlist.com/story/delhi-construction-workers-stage-protest-demand-e571fbec) |
| What stops during a ban | Stage III | [official schedule](https://caqm.nic.in/FileUploadDomain/WebsiteDocument/GRAP/GRAP%20Schedule/01fcdebf-83e1-4cfe-bc0c-d0b1470a4d4e.pdf) of September 2026 |
| Wage, work on 26 of 30 days, work during a ban | see `guess` in `study.py` | my guesses |

## Run it

```
python study.py    # about a minute, writes results.csv and paths.png
python pathways.py # about a minute, when should the city start to pay?
python -m pytest   # tests
python fit.py      # refits the smog, needs internet
python bans.py     # compares Delhi with 26 other cities, needs internet (22 MB)
python dust.py     # the same for coarse dust, less than a minute
```
