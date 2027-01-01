# Use SQL and the API

Bloodstat's API uses the same addresses, the same questions and the same fields as PostHog's API. Use [PostHog's API reference](https://posthog.com/docs/api) for what is on this page.

Send your key with every request. It is on the page **Set up**, and starts with `key_`:

```bash
curl "https://stats.yourcompany.com/api/projects/1/events/?limit=10" -H "Authorization: Bearer key_…"
```

There is one project, so you can put any number in the place of the 1. `environments` works in the place of `projects`.

## SQL

```bash
curl https://stats.yourcompany.com/api/projects/1/query/ \
  -H "Authorization: Bearer key_…" \
  -d '{"query": {"kind": "HogQLQuery", "query": "SELECT event, count() AS total FROM events WHERE timestamp > now() - INTERVAL 7 DAY GROUP BY event ORDER BY total DESC LIMIT 10"}}'
```

Or in the terminal, without a server:

```bash
bloodstat ask "SELECT properties.\$browser, uniq(person_id) FROM events GROUP BY 1 ORDER BY 2 DESC"
```

The SQL is the part of PostHog's HogQL that questions about events need:

- **Tables:** `events`, `sessions` and `persons`. A question can also read from another one: `FROM (SELECT …)`.
- **Properties:** `properties.$browser`, `properties.basket.size`, and `person.properties.plan`.
- **Functions:** about a hundred, such as `countIf`, `uniq`, `argMax`, `quantile(0.9)(x)`, `windowFunnel(3600)(timestamp, …)`, `toStartOfDay`, `dateDiff` and `now() - INTERVAL 7 DAY`.
- **People:** `person_id IN COHORT 'Regulars'`, and `person_id IN (SELECT person_id FROM events WHERE …)`.
- **Values:** `{"query": {"kind": "HogQLQuery", "query": "… WHERE event = {name}", "values": {"name": "order paid"}}}` puts a value in safely. A list goes with `IN {names}`.

## Compare a trend with the time before

Send this to `POST /api/projects/1/query/` to count orders on January 8–14 and January 1–7.

```json
{
  "query": {
    "kind": "TrendsQuery",
    "series": [{"kind": "EventsNode", "event": "order"}],
    "interval": "day",
    "dateRange": {"date_from": "2026-01-08", "date_to": "2026-01-14"},
    "compareFilter": {"compare": true}
  }
}
```

In `results`, the rows for the time you asked for come first. Each row has `compare: true` and a `compare_label` of `"current"` or `"previous"`. Read each row's own `days` alongside its `data`. With a breakdown, match rows by `order` and `breakdown_value`. The top values can differ between periods, and `hasMore` is true if either period had more values. Leave out `compareFilter` or set `compare` to `false` for the usual rows without these fields.

The previous period ends just before the first one starts. It covers the same span on the server's local clock, including both ends. With `explicitDate` and a start timestamp that includes a time zone, the span is measured in elapsed milliseconds. For example, `-7d` through today includes eight dates, so the comparison uses the eight dates before them. With `wStart`, `mStart`, `qStart` or `yStart` and no `date_to`, it uses the whole previous week, month, quarter or year.

### Choose another start

Set `"compareFilter": {"compare": true, "compare_to": "-4w"}` to move the start back four weeks. The January 8–14 example then compares with December 11–17. The range keeps its length even when the periods overlap. A month back from March 31 starts on the last day of February.

Use a negative whole number with `M` (minutes), `h`, `d`, `w`, `m` (months), `q` or `y`. The start moves on the local calendar. Both ends must exist on the server's clock. For a day-based relative range ending now, hourly and minute charts include the whole final comparison day. Explicit ranges and rolling hours or minutes keep their original span. The [Trends page](tour.md#trends) turns a chosen start date into an offset in days.

## Compare funnel steps

For an ordered `FunnelsQuery`, set `compareFilter.compare` to `true`. Each period runs independently with the same steps, filters and conversion window. You can also use `compare_to` as for trends.

```json
{
  "query": {
    "kind": "FunnelsQuery",
    "series": [{"kind": "EventsNode", "event": "enter"}, {"kind": "EventsNode", "event": "buy"}],
    "dateRange": {"date_from": "2026-01-08", "date_to": "2026-01-14"},
    "compareFilter": {"compare": true}
  }
}
```

The current steps come first, then the previous ones. Match them by `order` and `compare_label` (`current` or `previous`). With a breakdown, each group is a list of steps. Both periods have the same group order. Missing groups get zero counts. If a period exceeds `breakdown_limit`, raise the limit or narrow the filter so that different values do not get compared as Other.

Bloodstat adds two fields to compared steps. `conversion_rate` is the percentage of people who started that period's funnel and reached this step. Current steps also have `change_pp`, the current rate minus the previous rate in percentage points. For example, 75% after 20% gives 55. A rate with no entrants and a change missing either rate are `null`. Comparisons require a finite range and the steps view.

## Addresses

All of them start with `/api/projects/1/`.

| Address | What you can do | What you can ask with |
| --- | --- | --- |
| `query/` | Ask (`POST`) with a `HogQLQuery`, `TrendsQuery`, `FunnelsQuery`, `RetentionQuery` or `ExperimentQuery` | |
| `events/`, `events/{id}/` | Read | `event`, `distinct_id`, `person_id`, `after`, `before`, `properties`, `where`, `include_person` |
| `persons/`, `persons/{id}/` | Read | `distinct_id`, `email`, `search`, `properties` |
| `groups/`, `groups/find`, `groups_types/` | Read | `group_type_index`, `group_key`, `search` |
| `session_recordings/`, `session_recordings/{id}/`, `session_recordings/{id}/snapshots/` | Read | `distinct_ids`, `session_ids`, `date_from`, `date_to` |
| `heatmaps/`, and `/api/heatmap/` | Read [where people click](heatmaps.md#the-api) | `type`, `url_exact`, `url_pattern`, `date_from`, `date_to`, `viewport_width_min`, `viewport_width_max`, `aggregation` |
| `error_tracking/issues/`, `error_tracking/issues/{id}/` | Read, and change the `status` to `active`, `resolved` or `suppressed` (`PATCH`) | |
| `error_tracking/symbol_sets/bulk_check_upload` and what else PostHog's tools need | [Send source maps](source-maps.md) (`POST`) | |
| `feature_flags/`, `feature_flags/{id}/` | Read, make (`POST`), change (`PATCH`), delete (`DELETE`) | `search`, `key`, `active` |
| `feature_flags/{key}/remote_config/`, `feature_flags/local_evaluation/` | Read, as server SDKs do | |
| `cohorts/`, `cohorts/{id}/`, `cohorts/{id}/persons/` | The same as flags, and read who is in one | `search` |
| `cohorts/{id}/add_persons_to_static_cohort/`, `cohorts/{id}/remove_person_from_static_cohort/` | Change a fixed list (`PATCH`) with `person_ids` or a `person_id` | |
| `experiments/`, `experiments/{id}/` | The same as flags. `launch/`, `pause/`, `resume/`, `end/`, `ship_variant/`, `archive/`, `unarchive/` and `reset/` behind it do what they say (`POST`) | `search` |
| `surveys/`, `surveys/{id}/` | The same as flags. `launch/` and `stop/` behind it do what they say (`POST`) | `search` |
| `surveys/{id}/stats/`, `surveys/{id}/responses/`, `surveys/responses_count/` | Read what people answered | `date_from`, `date_to`, `include_per_question_stats`, `since`, `until` |
| `insights/`, `insights/{id}/` | Read, make (`POST`), change (`PATCH`), delete (`DELETE`) | `search` |
| `dashboards/`, `dashboards/1/` | Read, with the numbers of every chart | |
| `event_definitions/`, `property_definitions/` | Read | `search` |

Lists come in pages. `limit` is 100 if you leave it out, and 1,000 at most. `next` has the address of the next page. Only `session_recordings/` works in another way, as in PostHog: if `has_next` is true, ask again with a higher `offset`.

For the project itself there are `/api/projects/`, `/api/projects/1/` and `/api/users/@me/`, with their main fields.

With [source maps](source-maps.md), the frames of an error have `resolved`, `source`, `line`, `column` and `resolved_name`. In the API they have the code around the line as well, in `context`.

In SQL, an error is `properties.$issue`. In the API that is the `fingerprint` of an issue, next to its `id`.

## Differences from PostHog

- **Not in Bloodstat:** actions, logs, alerts, workflows and the data warehouse.
- **Not yet:** deleting one person. With `--keep`, everything older than some days is deleted.
- **One of each:** one project, one key and one dashboard. The key reads and changes everything, and has no scopes.
- **Less SQL:** there are no joins and no `WITH`.
- **Fewer kinds of questions.** A `TrendsQuery` splits by one property and can compare with the time before. A `FunnelsQuery` counts and compares steps in their order. An `ExperimentQuery` compares funnels and means. What Bloodstat can't answer, it refuses with a reason.
- **No list of test accounts.** `filterTestAccounts` leaves nobody out. Put such conditions in `properties`.
- **Flags, cohorts, experiments and surveys** take the fields of PostHog's API, and refuse a name that isn't one of them. A typing mistake can't turn a flag on for everybody. [What isn't there](flags.md#things-to-know)
- **Types of groups** get their number when an app first says something about one, so it can be another number than in PostHog.
- **The costs of AI calls** come from PostHog's price list, but sound and pictures count [at the price of text](ai-costs.md#things-to-know).
- **No IP addresses.** Bloodstat doesn't note them or look them up. `$ip` and `$geoip_country_code` are only there if your app or an import sends them. `$timezone` says roughly where somebody is.
- **What Bloodstat doesn't know is `null`,** such as `active_seconds` of a recording and `assignee` of an error.
