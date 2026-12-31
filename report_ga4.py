"""Read only daily GA4 totals and validated campaign placements for configured hosts."""
import re
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit

from campaign_links import OWNERS, PLATFORMS

SCOPE = "https://www.googleapis.com/auth/analytics.readonly"
PERIODS = (7, 30, 90)
PLACEMENTS = [p + "_" + o for p in PLATFORMS for o in OWNERS]
DIMENSIONS = ("date", "sessionManualCampaignName", "sessionManualCampaignId",
              "sessionManualSource", "sessionManualMedium", "sessionManualAdContent")
SPECS = (
    (("date",), ("sessions", "engagedSessions", "screenPageViews")),
    (DIMENSIONS, ("sessions", "engagedSessions")),
    (("date",), ("eventCount",)),
    (DIMENSIONS, ("eventCount",)),
    ((), ("activeUsers", "newUsers")),
)


def mapping(product):
    host = urlsplit(product["publicUrl"]).hostname
    prop, stream = product.get("ga4PropertyId", ""), product.get("ga4StreamId", "")
    for value in (prop, stream):
        if not isinstance(value, str) or value and not re.fullmatch(r"[1-9][0-9]{0,19}", value):
            raise ValueError("Use numeric GA4 property and stream IDs as strings")
    if stream and not prop:
        raise ValueError("Set a GA4 property ID before the stream ID")
    return [product["id"], host, prop, stream]


def parse_id(value, key):
    """Parse the documented identifier, never a user caption or URL."""
    prefix = "reel-" + key + "-"
    if not isinstance(value, str) or not value.startswith(prefix):
        return None
    part = value[len(prefix):]
    if not re.fullmatch(r"[0-9]{8}-[0-9]{2}", part) or part.endswith("-00"):
        return None
    try:
        return date(int(part[:4]), int(part[4:6]), int(part[6:8])).isoformat()
    except ValueError:
        return None


def filter_for(field, value, match="EXACT"):
    return {"filter": {"fieldName": field, "stringFilter": {
        "matchType": match, "value": value, "caseSensitive": True}}}


def interval(end, days):
    return {"startDate": (end - timedelta(days=days - 1)).isoformat(), "endDate": end.isoformat()}


def requests_for(product, end):
    key, host, prop, stream = mapping(product)
    if not prop:
        raise ValueError("Configure your GA4 property first")
    reports = []
    for dims, metrics in SPECS:
        terms = [filter_for("hostName", host)]
        if stream:
            terms.append(filter_for("streamId", stream))
        if "eventCount" in metrics:
            terms.append(filter_for("eventName", "sign_up"))
        if dims == DIMENSIONS:
            terms.append(filter_for("sessionManualCampaignName", "reel-" + key + "-", "BEGINS_WITH"))
        dates = [interval(end, 180)] if dims else [
            dict(interval(end, n), name="days" + str(n)) for n in PERIODS]
        reports.append({"dateRanges": dates, "dimensions": [{"name": f} for f in dims],
                        "metrics": [{"name": f} for f in metrics], "limit": "100000",
                        "dimensionFilter": {"andGroup": {"expressions": terms}}})
    return {"requests": reports}


def count(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,15}", value):
        raise ValueError("Expected an aggregate count")
    return int(value)


def unpack(product, end, response):
    reports = response["reports"]
    if len(reports) != len(SPECS):
        raise ValueError("Incomplete GA4 batch")
    daily, placement, users = {}, {}, {}
    first = (end - timedelta(days=179)).isoformat()
    zones, limited = set(), False
    rejected = 0
    for report, (dims, metrics) in zip(reports, SPECS):
        headers = [v["name"] for v in report.get("dimensionHeaders", [])]
        fields = [v["name"] for v in report["metricHeaders"]]
        if headers != list(dims or ("dateRange",)) or fields != list(metrics):
            raise ValueError("Unexpected GA4 schema")
        rows = report.get("rows", [])
        meta = report.get("metadata", {})
        if (report.get("rowCount", 0) != len(rows) or meta.get("dataLossFromOtherRow")
                or meta.get("samplingMetadatas") or meta.get("schemaRestrictionResponse", {}).get("activeMetricRestrictions")):
            raise ValueError("Incomplete GA4 report")
        if meta.get("timeZone"):
            zones.add(meta["timeZone"])
        limited |= bool(meta.get("subjectToThresholding"))
        seen = set()
        for row in rows:
            values = tuple(d["value"] for d in row["dimensionValues"])
            totals = [count(m["value"]) for m in row["metricValues"]]
            if len(values) != len(headers) or len(totals) != len(fields) or values in seen:
                raise ValueError("Unexpected or duplicate GA4 row")
            seen.add(values)
            if not dims:
                if values[0] not in {"days" + str(n) for n in PERIODS}:
                    raise ValueError("Unexpected period")
                users[values[0][4:]] = dict(active=totals[0], new=totals[1])
                continue
            day = datetime.strptime(values[0], "%Y%m%d").date().isoformat()
            if not first <= day <= end.isoformat():
                raise ValueError("Date out of range")
            if dims == DIMENSIONS:
                _, code, tag, platform, medium, content = values
                if (not parse_id(code, product["id"]) or code != tag or platform not in PLATFORMS
                        or medium != "social" or content not in [o + "-reel" for o in OWNERS]):
                    rejected += 1
                    continue
                channel = platform + "_" + content[:-5]
                target = placement.setdefault((day, code, channel), {
                    "date": day, "campaign": code, "placement": channel})
            else:
                target = daily.setdefault(day, {"date": day})
            if fields == ["eventCount"]:
                target["signups"] = totals[0]
            else:
                target.update(sessions=totals[0], engaged=totals[1])
                if dims != DIMENSIONS:
                    target["views"] = totals[2]
    if len(zones) > 1:
        raise ValueError("Conflicting GA4 time zones")
    return {"binding": mapping(product), "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "end": end.isoformat(), "first": min(daily, default=end.isoformat()),
            "zone": next(iter(zones), ""),
            "limited": limited, "skipped": rejected, "daily": list(daily.values()),
            "placements": list(placement.values()), "users": users}


def authorized():
    # Optional dependency. Never load a credential from a run folder or settings.
    import google.auth
    from google.auth.transport.requests import AuthorizedSession
    credentials, _ = google.auth.default(scopes=[SCOPE])
    return AuthorizedSession(credentials)


def fetch(session, product, end):
    body = requests_for(product, end)
    url = ("https://analyticsdata.googleapis.com/v1beta/properties/"
           + mapping(product)[2] + ":batchRunReports")
    response = session.post(url, json=body, timeout=(6, 45), allow_redirects=False)
    if response.status_code != 200:
        raise ValueError("GA4 returned HTTP " + str(response.status_code))
    return unpack(product, end, response.json())
