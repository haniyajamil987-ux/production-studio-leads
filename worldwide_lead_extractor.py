import os
import json
import re
import urllib.request
import urllib.parse
from datetime import datetime, timezone
from html.parser import HTMLParser

CITIES = [
    ("New York", "USA"),
    ("Los Angeles", "USA"),
    ("Toronto", "Canada"),
    ("Vancouver", "Canada"),
    ("Berlin", "Germany"),
    ("Munich", "Germany"),
    ("Sydney", "Australia"),
    ("Melbourne", "Australia"),
]

def fetch(url, data=None):
    req = urllib.request.Request(
        url,
        data=data,
        headers={"User-Agent": "WorldwideLeadResearch/1.0"}
    )
    with urllib.request.urlopen(req, timeout=35) as r:
        return r.read().decode("utf-8", errors="ignore")

def main():
    day = datetime.now(timezone.utc).toordinal()
    city, country = CITIES[day % len(CITIES)]

    query = f"""
    [out:json][timeout:25];
    area["name"="{city}"]["boundary"="administrative"]->.a;
    (
      node["shop"](area.a);
      node["office"](area.a);
      node["amenity"~"restaurant|cafe|clinic|beauty_salon"](area.a);
      way["shop"](area.a);
      way["office"](area.a);
      way["amenity"~"restaurant|cafe|clinic|beauty_salon"](area.a);
    );
    out center tags 100;
    """

    url = "https://overpass-api.de/api/interpreter"
    data = urllib.parse.urlencode({"data": query}).encode()
    result = json.loads(fetch(url, data))

    leads = []

    for item in result.get("elements", []):
        tags = item.get("tags", {})
        name = tags.get("name")
        if not name:
            continue

        website = tags.get("website") or tags.get("contact:website") or ""
        email = tags.get("email") or tags.get("contact:email") or ""
        phone = tags.get("phone") or tags.get("contact:phone") or ""

        social = {
            "Instagram": tags.get("contact:instagram", "Not Found"),
            "Facebook": tags.get("contact:facebook", "Not Found"),
            "LinkedIn": "Not Found"
        }

        if website:
            try:
                page = fetch(website if website.startswith("http") else "https://" + website)
                found = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", page)
                if not email and found:
                    email = found[0]

                for key, pattern in [
                    ("Instagram", r"https?://(?:www\.)?instagram\.com/[^\s\"']+"),
                    ("Facebook", r"https?://(?:www\.)?facebook\.com/[^\s\"']+"),
                    ("LinkedIn", r"https?://(?:www\.)?linkedin\.com/[^\s\"']+")
                ]:
                    match = re.search(pattern, page)
                    if match:
                        social[key] = match.group(0).rstrip(".,)")
            except Exception:
                pass

        leads.append({
            "Record Key": str(item["type"]) + "-" + str(item["id"]),
            "Business Name": name,
            "Email": email or "Not Found",
            "Phone": phone or "Not Found",
            "Website": website or "Not Found",
            "Instagram": social["Instagram"],
            "Facebook": social["Facebook"],
            "LinkedIn": social["LinkedIn"],
            "City": city,
            "Country": country,
            "Industry": tags.get("shop") or tags.get("office") or tags.get("amenity", "Not Found"),
            "Activity Status": "UNVERIFIED",
            "Evidence Date": "Not Found",
            "Evidence Source": "Not Found",
            "Google Maps URL": "Not Found"
        })

    endpoint = os.environ["SHEETS_WEBAPP_URL"]
    token = os.environ["SHEETS_TOKEN"]

    payload = json.dumps({"token": token, "rows": leads}).encode()

    response = fetch(endpoint, payload)
    print("City:", city, country)
    print("Leads found:", len(leads))
    print("Receiver response:", response)

if __name__ == "__main__":
    main()
