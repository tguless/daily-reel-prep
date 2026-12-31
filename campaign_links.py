"""Prepare UTM links and a local report. Only an explicitly enabled GA4 check goes online."""
import argparse
from ipaddress import ip_address
from datetime import date
import json
from pathlib import Path
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

PLATFORMS = ("linkedin", "facebook", "instagram")
OWNERS = ("company", "personal")


def slug(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value) or len(value) > 40:
        raise ValueError("Use a short, public lowercase product ID with optional hyphens")
    return value


def campaign(settings, product_id, day, number=1):
    slug(product_id)
    if product_id == "sample":
        raise ValueError("Replace the sample product")
    if date.fromisoformat(day).isoformat() != day or type(number) is not int or not 1 <= number <= 99:
        raise ValueError("Use YYYY-MM-DD and a post number from 1 to 99")
    matches = [p for p in settings["products"] if p["id"] == product_id]
    if len(matches) != 1 or matches[0].get("enabled") is not True:
        raise ValueError("Expected exactly one enabled product with this ID")
    page = matches[0]["publicUrl"]
    url = urlsplit(page)
    if (url.scheme != "https" or not url.hostname or url.username is not None or
            url.password is not None or any(c.isspace() for c in page) or "\\" in page
            or url.hostname in ("localhost", "example.org", "example.com", "example.net")):
        raise ValueError("Use a verified public HTTPS page with no credentials or placeholder host")
    host = url.hostname.rstrip(".")
    try:
        addr = ip_address(host)
    except ValueError:
        addr = None
    if (addr is not None and not addr.is_global or
            addr is None and ("." not in host or host.endswith((".local", ".localhost", ".internal")))):
        raise ValueError("Use a public hostname, not a private network address")
    _ = url.port
    # Preserve the literal public query and anchor. Refuse to replace earlier attribution.
    for name, _ in parse_qsl(url.query, keep_blank_values=True):
        if name.lower() in ("access_token", "auth", "key", "api_key", "code", "token", "password",
                            "email", "signature", "x-amz-signature", "invite", "session"):
            raise ValueError("Remove private parameters before generating public links")
        if name.lower().startswith("utm_") or name.lower() in ("fbclid", "gclid", "msclkid"):
            raise ValueError("Start with a clean landing page without prior campaign parameters")
    code = "reel-" + product_id + "-" + day.replace("-", "") + "-" + str(number).zfill(2)
    links = {}
    for platform in PLATFORMS:
        for owner in OWNERS:
            params = urlencode({"utm_id": code, "utm_campaign": code, "utm_source": platform,
                                "utm_medium": "social", "utm_content": owner + "-reel"})
            query = url.query + ("&" if url.query else "") + params
            links[platform + "_" + owner] = urlunsplit(url._replace(query=query))
    return {"campaignId": code, "postDate": day, "postNumber": number, "links": links}


def save(record, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with destination.open("x", encoding="utf-8") as stream:
            json.dump(record, stream, indent=2)
            stream.write("\n")
    except FileExistsError:
        if json.loads(destination.read_text(encoding="utf-8")) != record:
            raise ValueError("A different link set already exists. Review the plan before changing links.")


def check_caption(record, placement, path):
    text = path.read_text(encoding="utf-8-sig")
    expected = record["links"][placement]
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if (len(lines) < 2 or lines[-2] != expected or not lines[-1].startswith("#") or
            text.count(expected) != 1 or sum(text.count(u) for u in record["links"].values()) != 1):
        raise ValueError("Place exactly the assigned URL on its own line before the final hashtag line")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("product")
    parser.add_argument("date", help="Local post date in YYYY-MM-DD form")
    parser.add_argument("--post", default=1, type=int)
    parser.add_argument("--check", action="store_true", help="Check the six exact local caption files")
    args = parser.parse_args()
    try:
        settings = json.loads(Path("local/settings.json").read_text(encoding="utf-8-sig"))
        record = campaign(settings, args.product, args.date, args.post)
        folder = Path("runs", args.date, args.product)
        target = folder / "campaign-links.json"
        if args.check:
            if json.loads(target.read_text(encoding="utf-8")) != record:
                raise ValueError("Saved links do not match the planned campaign")
            for placement in record["links"]:
                check_caption(record, placement, folder / "captions" / (placement + ".txt"))
            print("All six drafts include the correct tracked URL.")
        else:
            save(record, target)
            print(target)
            print(json.dumps(record, indent=2))
        from dashboard import morning
        morning(settings, args.check)
    except (ValueError, TypeError, KeyError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
