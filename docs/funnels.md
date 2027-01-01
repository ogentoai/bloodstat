# Funnels, retention and cohorts

## Funnels

A funnel shows how many people go from one step to the next. Every tube holds as much blood as there are people left.

<picture><source media="(prefers-color-scheme: dark)" srcset="funnels-dark.png"><img src="funnels.png" alt="A funnel as five tubes of blood, from the first page to a paid order"></picture>

A step is an event, such as `order paid`, or a page, such as `/checkout`. People have to do the steps in this order, and can do anything in between. You say how much time they have, and you can split the funnel by browser, device, system, source or campaign. Somebody counts for the first value that they had. After 25 values, all others stand together under Other.

Below each tube stands how many people went on, and in how much time. Click on **stopped here** to see who didn't.

Choose **Previous period** under **Compare**, then **Show**. Below the tubes, the table shows how many people reached each step and what share of the first step they represent in each period. A change from 40% to 50% is +10 percentage points. A dash means a period had no entrants. The tubes and **stopped here** links still describe the current period. The comparison is available for every range except **All**.

## Retention

Who comes back, and after how long? Each row has the people who came for the first time in the same week. Each cell says which part of them came back. The redder, the more.

<picture><source media="(prefers-color-scheme: dark)" srcset="retention-dark.png"><img src="retention.png" alt="Retention as a table that is redder where more people came back"></picture>

You can also look at days or months, and choose what counts as coming, and as coming back. The week that isn't over yet has stripes.

## Cohorts

A cohort is a group of people who have something in common, such as everybody who paid twice in the last 30 days. It keeps itself up to date.

Over the [API](api.md) a cohort can say more: who did something for the first time, stopped, or started again, who did one thing after another, and who does something in most weeks. With `is_static` it is a fixed list, of the people that you name or of everybody who fits now.

Use a cohort:

- for a [flag](flags.md), and through a flag for a survey,
- in SQL: `WHERE person_id IN COHORT 'Regulars'`,
- to see who is in it, on its own page.

## On the overview, and in SQL

**Add to overview** keeps a funnel or a retention table on the overview.

In SQL, `windowFunnel` says how many of the steps somebody did:

```sql
SELECT person_id, windowFunnel(1209600)(timestamp, event = '$pageview', event = 'order paid') AS steps
FROM events
GROUP BY person_id
```

The first number is how many seconds they have.

Over the [API](api.md), `query/` takes PostHog's own `FunnelsQuery`, `RetentionQuery` and `TrendsQuery`, with their formulas, splits and running totals. What Bloodstat can't do with one, it refuses with a reason, instead of leaving it out. [`insights.py`](../bench/insights.py) asks 37 such questions, and works the same out in plain Python.
