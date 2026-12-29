# Delhi has smog. When should building sites close?

When the air in Delhi gets "Severe" (an AQI above 400), building work has to stop. In the winter
of 2025-26 that happened three times, for 41 days together. Only 10 of those days were Severe.

Closing the sites may help against the smog. But most building workers are paid by the day. In a
survey of 3,196 of them, 66% said that their family can't live for more than a week without work.

So on a bad evening the city has to choose: close now, or wait? And when to open again? This model
goes to one real evening, 12 December 2025, when the AQI was 349 and rising. It stops there,
makes copies of the city, and tries another rule in each copy.

![The AQI of last winter, and the workers in debt for four rules](paths.png)

## What comes out

Means of 100 futures, from 12 December to 20 February. A ban here takes away 10% of the smog if it
lasts. Nobody knows that number well, see below.

| Close when the AQI is | Open again at | Days closed | Severe days | Workers in debt at the end |
| --- | --- | --- | --- | --- |
| never | | 0 | 5.2 | 35% |
| above 400 | 400 | 4.7 | 4.7 | 49% |
| above 400 | 350 | 7.6 | 4.5 | 53% |
| above 400 | 300 | 14.1 | 4.2 | 60% |
| above 350 | 300 | 25.1 | 3.7 | 69% |
| above 400, and all workers are paid | 300 | 14.1 | 4.2 | 26% |

- **Closing early helps a little and costs a lot.** It takes 16 closed days to avoid one Severe
  day. If you only close after a Severe day, it takes 9.
- **A ban is slow.** Two thirds of today's smog is still there tomorrow, so on its first day a ban
  only does a third of what it can do. But in the last five winters, 15 of the 32 Severe spells
  were over after one day.
- **The second ban hurts more than the first.** On 12 December more than half of the workers in
  the model are in debt already, because of the 15 days in November.
- **Who gets paid matters more than the dates.** The city paid 10,000 rupees, but only to
  registered workers, and that is about one in five. The rule is the same in the last row, only
  everybody is registered.

## Why copy the city while it's running?

The question is about this city on this evening: its smog, and workers who already lost 15 days.
From there on nobody knows the weather, so each rule needs many futures.

It matters which random numbers the copies get. I compared closing early with never closing:

- One copy for each rule, each with its own weather: in 36% of the pairs, closing early seems to
  give more Severe days. That is only luck.
- Both rules get the same weather: that never happens.

So copies for different rules should share their random numbers, and copies for the same rule
should not. In the code this is `go_on` in [study.py](study.py).

## Can you trust it?

**The smog, partly.** The smog of a day follows from the day before and the weather, with a formula
fitted on four winters. With only the weather of the fifth winter, 2025-26, it gives an AQI that is
38 points off on average (correlation 0.81). If you always guess the usual AQI, you are 68 off. It
gives too many days above 300, and 17 Severe days on average for that winter instead of 10.

**The effect of a ban is a guess.** I tried 0%, 5%, 10% and 20%. The order of the rules stays the
same, but with 0% a ban avoids nothing, of course. The bans of the past are also in the data that
the formula is fitted on.

**The workers are simple.** The survey was done during the lockdown of 2020, when many had already
lost work. In the model nobody has a loan at the start, finds other work, or leaves the city. I
also tried three times the savings, higher wages, and half of the work going on during a ban. The
numbers change a lot, the order of the rules doesn't.

**This doesn't say that bans are bad.** Smog makes people ill, also the workers, and the model
doesn't count that. A ban also stops older cars, and that is only in the 10%.

## Where the numbers come from

| What | Value | Source |
| --- | --- | --- |
| AQI of each day | `days.csv` | [CPCB bulletins](https://cpcb.nic.in/AQI_Bulletin.php), collected by [UrbanEmissions.info](https://github.com/urbanemissions-info/AQI_bulletins) |
| Weather | see `fit.py` | ERA5, from [Open-Meteo](https://open-meteo.com/) (CC BY 4.0) |
| Days with a ban | 11 to 26 Nov, 13 Dec to 2 Jan, 16 to 22 Jan | Government releases of [26 November](https://pib.gov.in/PressReleasePage.aspx?PRID=2195000), [2 January](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2210942) and [22 January](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2217354) |
| Savings | 66% a week or less, 22% a month | [Jan Sahas, 2020](https://respect.international/wp-content/uploads/2020/07/voices-of-the-invisable-citizen-.pdf), page 14 |
| Registered workers | 2.6 of 13 lakh | [The Tribune](https://www.tribuneindia.com/news/delhi/dead-helpline-defunct-portal-how-construction-workers-locked-out-of-welfare-plans/) |
| Pay during a ban | 10,000 rupees for 16 days | [Business Standard](https://www.business-standard.com/india-news/delhi-govt-10-000-workers-hit-grap-curbs-kapil-mishra-125121700504_1.html) |
| Interest | 5% a month | what one mason pays, in a [news report](https://khanlist.com/story/delhi-construction-workers-stage-protest-demand-e571fbec) |
| Wage, work on 26 of 30 days, 10% of the work goes on | | my assumptions |

## Run it

```
python study.py    # about a minute, writes results.csv and paths.png
python -m pytest   # tests
python fit.py      # refits the smog, needs internet
```
