"""Local daily report. Data and settings stay in the owner's ignored folders."""
import csv
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import tempfile
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from campaign_links import campaign, check_caption, slug
import report_ga4 as ga

HERE = Path(__file__).resolve().parent
LOCAL = Path("local")
RUNS = Path("runs")
TRAFFIC = ("sessions", "engaged", "views", "signups")
USAGE = ("requests", "registrations", "activations")
CHANNELS = tuple(ga.PLACEMENTS)


def save_file(path, text):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temp = None
    try:
        with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8",
                                         delete=False, newline="\n") as out:
            temp = Path(out.name)
            out.write(text)
        os.replace(temp, path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)


def write_json(path, value):
    save_file(path, json.dumps(value, indent=2) + "\n")


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def iso(value):
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError("Use an ISO calendar date")
    return value


def products(settings):
    result, bindings = {}, []
    for item in settings["products"]:
        if item.get("enabled") is not True:
            continue
        key = slug(item["id"])
        if not str(item["name"]).strip() or len(str(item["name"])) > 140:
            raise ValueError("Check the public product name")
        campaign(settings, key, "2024-01-01")
        _, host, prop, stream = ga.mapping(item)
        for old_host, old_prop, old_stream in bindings:
            if prop and host == old_host and prop == old_prop and (
                    not stream or not old_stream or old_stream == stream):
                raise ValueError("Overlapping analytics sources. Use distinct stream IDs.")
        bindings.append((host, prop, stream))
        result[key] = item
    if not result:
        raise ValueError("Enable at least one non-sample product in local/settings.json")
    return result


def today(settings):
    zone = settings.get("timezone")
    try:
        if zone:
            return datetime.now(ZoneInfo(zone)).date(), ""
    except ZoneInfoNotFoundError:
        pass
    return date.today(), "Using the computer date. Check the configured time zone and install tzdata."


def analytics_path(key):
    return LOCAL/"dashboard-cache"/(slug(key) + ".json")


def status_path(key):
    return LOCAL/"dashboard-cache"/(slug(key) + ".status.json")


def sync(settings, session=None):
    roster = products(settings)
    active = [p for p in roster.values() if p.get("ga4PropertyId")]
    if not active:
        return 0
    end = today(settings)[0]
    own = session is None
    connection_error = None
    if own:
        try:
            session = ga.authorized()
        except Exception as exc:
            connection_error = type(exc).__name__
    failures = 0
    try:
        for p in active:
            key = p["id"]
            try:
                if not session:
                    raise RuntimeError("Missing connection")
                result = ga.fetch(session, p, end)
                write_json(analytics_path(key), result)
                status_path(key).unlink(missing_ok=True)
            except Exception as exc:
                # Do not persist raw exceptions, the request, tokens or API response.
                error = connection_error or type(exc).__name__
                if getattr(exc, "args", ()) and exc.args[0] in [
                        "GA4 returned HTTP " + str(n) for n in (400, 401, 403, 404, 429, 500, 503)]:
                    error = exc.args[0]
                failures += 1
                write_json(status_path(key), {"binding": ga.mapping(p), "error": error})
                print(key, "GA4 refresh failed", error, "See DASHBOARD.md")
    finally:
        if own and session:
            session.close()
    return failures


def aggregate_csv(path, roster, placements=False):
    """The only inputs are explicitly typed aggregate columns."""
    data = {k: [] for k in roster}
    if not path.exists():
        return data
    required = {"date", "product"}
    if placements:
        required.update(("campaign", "placement"))
    allowed = set(USAGE + TRAFFIC)
    if placements:
        allowed -= {"requests", "views"}
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as src:
        reader = csv.DictReader(src)
        headers = reader.fieldnames or []
        if (len(set(headers)) != len(headers) or not required <= set(headers)
                or not set(headers) <= required | allowed or not set(headers) & allowed):
            raise ValueError(path.name + " needs the aggregate columns in DASHBOARD.md")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(path.name + " has a malformed row")
            key, day = slug(row["product"]), iso(row["date"])
            if key not in roster:
                continue
            unique = (key, day)
            entry = {"date": day}
            if placements:
                code, channel = row["campaign"], row["placement"]
                if not ga.parse_id(code, key) or channel not in CHANNELS:
                    raise ValueError("Unknown campaign or placement in " + path.name)
                unique += (code, channel)
                entry.update(campaign=code, placement=channel)
            if unique in seen:
                raise ValueError("Duplicate aggregate in " + path.name)
            seen.add(unique)
            for field in allowed:
                if row.get(field, "") != "":
                    if roster[key].get("ga4PropertyId") and field in TRAFFIC:
                        raise ValueError("Do not mix GA4 and CSV traffic for the same product")
                    entry[field] = ga.count(row[field])
            if "engaged" in entry and entry["engaged"] > entry.get("sessions", -1):
                raise ValueError("Check engaged and total sessions")
            if set(entry) & allowed:
                data[key].append(entry)
    return data


def plans(p, warnings):
    key = p["id"]
    result = {}
    for path in sorted(RUNS.glob("????-??-??/" + key + "/campaign-links.json")):
        try:
            if path.resolve().parent != RUNS.resolve()/path.parent.parent.name/key:
                raise ValueError("Unexpected run directory")
            if path.is_symlink():
                raise ValueError("Unexpected link file")
            record = load(path)
            day = iso(path.parent.parent.name)
            expected = campaign({"products": [p]}, key, day, record["postNumber"])
            code = expected["campaignId"]
            if code in result or record["campaignId"] != code or record["postDate"] != day:
                raise ValueError("Campaign ID mismatch")
            links = {}
            if record == expected:
                links = record["links"]
            else:
                warnings.append(code + " · Landing page changed. Review the original links before reuse.")
            checked = bool(links)
            for channel in links:
                cap = path.parent/"captions"/(channel + ".txt")
                try:
                    if cap.is_symlink() or cap.resolve().parent != path.parent.resolve()/"captions":
                        raise ValueError("Unexpected draft path")
                    check_caption(record, channel, cap)
                except (OSError, ValueError):
                    checked = False
                    break
            result[code] = {"date": day, "links": links, "checked": checked, "posted": {}}
        except (OSError, ValueError, TypeError, KeyError):
            warnings.append(key + " · Review the saved link set for " + path.parent.parent.name)
    return result


def mark(settings, product, code, channel, on):
    key = slug(product)
    p = products(settings)[key]
    if not ga.parse_id(code, key) or channel not in CHANNELS:
        raise ValueError("Unknown post or placement")
    if code not in plans(p, []):
        raise ValueError("Open a saved campaign to record publication")
    path = LOCAL/"published"/code/(channel + ".json")
    if on is None:
        path.unlink(missing_ok=True)
    else:
        if iso(on) > today(settings)[0].isoformat():
            raise ValueError("Confirm publication only after it happened")
        if path.exists() and load(path) != {"date": on}:
            raise ValueError("Clear the previous confirmation before changing its date")
        write_json(path, {"date": on})


def report(settings, as_of=None):
    roster = products(settings)
    day, warning = today(settings)
    end = as_of or day
    result = {"date": end.isoformat(), "demo": False, "brand": str(settings.get("brand", ""))[:100],
              "warnings": [warning] if warning else [], "items": [], "channels": CHANNELS}
    usage = aggregate_csv(LOCAL/"usage.csv", roster)
    places = aggregate_csv(LOCAL/"placements.csv", roster, True)
    for key, p in roster.items():
        current = plans(p, result["warnings"])
        for code, plan in current.items():
            for channel in CHANNELS:
                proof = LOCAL/"published"/code/(channel + ".json")
                if proof.is_file():
                    plan["posted"][channel] = iso(load(proof)["date"])
        item = {"key": key, "name": str(p["name"]), "host": urlsplit(p["publicUrl"]).hostname,
                "campaigns": current, "daily": usage[key], "placements": places[key],
                "source": "CSV" if usage[key] or places[key] else "No source",
                "users": {}, "error": "", "limited": False}
        if p.get("ga4PropertyId"):
            binding = ga.mapping(p)
            item["source"] = "GA4"
            cache = load(analytics_path(key)) if analytics_path(key).exists() else {}
            if cache.get("binding") == binding:
                daily = {r["date"]: dict(r) for r in usage[key]}
                for r in cache["daily"]:
                    daily.setdefault(r["date"], {}).update(r)
                item["daily"] = list(daily.values())
                # Owner-supplied milestones can accompany GA traffic. Never infer
                # link-level conversions by distributing a property's daily totals.
                def placement_key(row):
                    return row["date"], row["campaign"], row["placement"]
                merged = {placement_key(r): dict(r) for r in places[key]}
                for row in cache["placements"]:
                    merged.setdefault(placement_key(row), {}).update(row)
                item["placements"] = list(merged.values())
                for field in ("at", "users", "end", "first", "zone", "limited"):
                    item[field] = cache[field]
                if cache["skipped"]:
                    result["warnings"].append(key + " · Some tracking fields did not match. Check your links.")
                if not cache["daily"] and not cache["placements"]:
                    item["source"] = "Awaiting traffic"
            if status_path(key).exists():
                status = load(status_path(key))
                if status["binding"] == binding:
                    item["error"] = status["error"]
            if not item.get("at"):
                item["source"] = "Needs sync"
            elif (end.isoformat() != item["end"] or
                  datetime.now(timezone.utc) - datetime.fromisoformat(item["at"]) > timedelta(hours=24)):
                item["error"] = item["error"] or "Refresh due"
        for row in item["placements"]:
            code = row["campaign"]
            post_date = ga.parse_id(code, key)
            if not post_date or row["placement"] not in CHANNELS:
                raise ValueError("Unexpected cached placement")
            current.setdefault(code, {"date": post_date, "observed": True,
                                      "links": {}, "posted": {}, "checked": False})
        result["items"].append(item)
    return result
