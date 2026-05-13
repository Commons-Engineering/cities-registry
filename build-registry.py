"""
Build the cloudsters cities registry from GeoNames open data.

Inputs (downloaded to the same folder):
  - cities15000.txt         GeoNames cities >=15k pop (we filter to >=100k)
  - countryInfo.txt         Country -> continent, primary languages
  - alternateNamesV2.txt    Lang-tagged alternate names per geonameid

Output:
  - cities.yaml             Master registry, ~6k cities >=100k pop globally
  - regions.yaml            Country-code -> cloudsters region mapping

Slug rule (A-mixed):
  - Country primary language uses Latin script with diacritics:
      slug = ASCII-fied local-lang name (Muenchen, Wien, Koeln)
  - Country primary language uses non-Latin script:
      slug = asciiname from GeoNames (Tokyo, Beijing, Moscow, Cairo)
  - English alias = slugified English name when it differs from slug
"""

import sys
import re
import unicodedata
from collections import defaultdict, Counter
from pathlib import Path

import yaml

sys.stdout.reconfigure(encoding="utf-8")

DATA_DIR = Path(__file__).parent
OUT_DIR = DATA_DIR / "out"
OUT_DIR.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Region mapping
# ---------------------------------------------------------------------------

# MENA per cloudsters' working definition: North Africa + Middle East + Turkey.
# (Sahel countries like Burkina Faso, Mauritania remain AFRICA — they can be
# reassigned to a Sahel-Maghreb sub-region later if the federation decides.)
MENA_COUNTRIES = {
    "DZ", "BH", "EG", "IR", "IQ", "IL", "JO", "KW", "LB", "LY",
    "MA", "OM", "PS", "QA", "SA", "SY", "TN", "TR", "AE", "YE",
}

# Continent code -> default cloudsters region
CONTINENT_REGION = {
    "EU": "europe",
    "NA": "americas",
    "SA": "americas",
    "AS": "asia-pacific",
    "OC": "asia-pacific",
    "AF": "africa",
    "AN": None,  # Antarctica - skip
}


def cloudsters_region(country_code: str, continent: str) -> str | None:
    if country_code in MENA_COUNTRIES:
        return "mena"
    return CONTINENT_REGION.get(continent)


# ---------------------------------------------------------------------------
# Latin-script-language detection
# ---------------------------------------------------------------------------

# Languages whose orthography uses Latin alphabet (with or without diacritics).
# When the country's primary language is one of these, prefer the local-lang
# alternate name as the basis for the slug.
LATIN_LANGS = {
    "de","fr","it","es","pt","nl","en","da","sv","no","nb","nn","fi","et","lv","lt","pl","cs","sk","hu","ro","hr","sl","is","ga","cy","mt","sq","tr","tk","az","uz","ms","id","vi","sw","af","sm","mi","haw","fil","tl","ca","eu","gl","oc","co","la","eo","ku","so","mg","yo","ig","ha","sn","st","tn","ts","ve","xh","zu","wo","ff","ny","rw","rn","lg","ee","ak","tw","fon","bm",
}


# ---------------------------------------------------------------------------
# Slugification
# ---------------------------------------------------------------------------

# Map of "preserve-as-2-letters" diacritics commonly used in romanisation.
# These are applied BEFORE general unicode normalisation strips diacritics.
PRESERVE_DIACRITICS = {
    "ü": "ue", "Ü": "Ue",
    "ö": "oe", "Ö": "Oe",
    "ä": "ae", "Ä": "Ae",
    "ß": "ss",
    "æ": "ae", "Æ": "Ae",
    "ø": "oe", "Ø": "Oe",
    "å": "aa", "Å": "Aa",
}


def slugify(name: str) -> str:
    if not name:
        return ""
    s = name.strip()
    # Apply german/scandi-style preservations first
    for k, v in PRESERVE_DIACRITICS.items():
        s = s.replace(k, v)
    # Normalize and strip remaining diacritics
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    # Lowercase, replace whitespace with hyphens
    s = s.lower()
    s = re.sub(r"[\s_]+", "-", s)
    # Keep ASCII letters, digits, hyphens
    s = re.sub(r"[^a-z0-9-]", "", s)
    # Collapse multiple hyphens
    s = re.sub(r"-+", "-", s).strip("-")
    return s


# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------

# Cities below 100k that are federation-relevant (cloudsters nodes despite
# small population — e.g., legal-spine cities, founding places). These are
# manually included even though they don't meet the population threshold.
CLOUDSTERS_EXCEPTIONS = {
    "2657908": "Zug",  # CH legal spine (cloudster COMMONS AG) — pop ~30k, kept by federation rule
}

print("Loading cities15000...")
city_rows = []
with open(DATA_DIR / "cities15000.txt", encoding="utf-8") as f:
    for line in f:
        parts = line.rstrip("\n").split("\t")
        if not parts[14]:
            continue
        pop = int(parts[14])
        if pop < 100_000 and parts[0] not in CLOUDSTERS_EXCEPTIONS:
            continue
        city_rows.append(parts)
print(f"  {len(city_rows)} cities >= 100k pop (+ {len(CLOUDSTERS_EXCEPTIONS)} federation exceptions)")

print("Loading countryInfo...")
country_info = {}
with open(DATA_DIR / "countryInfo.txt", encoding="utf-8") as f:
    for line in f:
        if line.startswith("#") or not line.strip():
            continue
        parts = line.rstrip("\n").split("\t")
        if len(parts) < 19:
            continue
        cc, name, continent = parts[0], parts[4], parts[8]
        langs = []
        for langtag in parts[15].split(","):
            base = langtag.split("-")[0].strip()
            if base:
                langs.append(base)
        country_info[cc] = {
            "name": name,
            "continent": continent,
            "languages": langs,
        }
print(f"  {len(country_info)} countries")

print("Loading alternateNamesV2 (this takes ~20s)...")
city_ids = {c[0] for c in city_rows}
city_alts = defaultdict(list)
with open(DATA_DIR / "alternateNamesV2.txt", encoding="utf-8") as f:
    for line in f:
        parts = line.rstrip("\n").split("\t")
        if len(parts) < 8:
            continue
        geoid = parts[1]
        if geoid not in city_ids:
            continue
        city_alts[geoid].append({
            "lang": parts[2],
            "name": parts[3],
            "pref": parts[4] == "1",
            "short": parts[5] == "1",
            "colloquial": parts[6] == "1",
            "historic": parts[7] == "1",
        })
print(f"  Alternates loaded for {len(city_alts)} cities")


# ---------------------------------------------------------------------------
# Helpers to pick names
# ---------------------------------------------------------------------------

def pick_alt(alts, lang_code):
    """Pick best alternate name for a given language. Excludes historic and
    colloquial forms (which would put nicknames like "Los Madriles" ahead of
    the canonical "Madrid"). Short names are KEPT — they are often the
    canonical form. Preferred (isPreferredName) wins."""
    candidates = [a for a in alts
                  if a["lang"] == lang_code
                  and not a["historic"]
                  and not a.get("colloquial", False)]
    if not candidates:
        return None
    pref = [a for a in candidates if a["pref"]]
    return (pref[0] if pref else candidates[0])["name"]


# ---------------------------------------------------------------------------
# Build registry
# ---------------------------------------------------------------------------

print("\nBuilding registry...")
registry = []
skipped_no_region = 0

for c in city_rows:
    geoid = c[0]
    name = c[1]
    asciiname = c[2]
    lat = float(c[4])
    lng = float(c[5])
    cc = c[8]
    admin1 = c[10]
    pop = int(c[14])
    tz = c[17]

    country = country_info.get(cc, {})
    continent = country.get("continent", "")
    region = cloudsters_region(cc, continent)
    if not region:
        skipped_no_region += 1
        continue

    langs = country.get("languages", [])
    alts = city_alts.get(geoid, [])

    # Pick the language used for the LOCAL display name and slug:
    #   1. If English is in the country's official languages AND there are
    #      multiple languages, prefer English (covers ZA, IN, NG, KE, GH, MY,
    #      SG, PH, MT, etc. — English as lingua-franca-display)
    #   2. Else: if the PRIMARY (first-listed) language uses Latin script,
    #      use it (Germany→de, France→fr, Spain→es, …)
    #   3. Else: fall back to asciiname (international romanisation —
    #      Russia→Moscow, Ukraine→Kyiv, Japan→Tokyo, Egypt→Cairo, …)
    #
    # We deliberately do NOT walk down the country's language list looking
    # for any Latin alt — that would pick e.g. Polish for Ukraine, which is
    # wrong. Either the primary language is Latin, or we use asciiname.
    has_en = any(l == "en" for l in langs)
    display_lang = None
    if has_en and len(langs) > 1:
        display_lang = "en"
    elif langs and langs[0] in LATIN_LANGS:
        display_lang = langs[0]

    local_name = None
    if display_lang:
        local_name = pick_alt(alts, display_lang)
    if not local_name:
        local_name = name  # GeoNames default

    # English name (always pulled separately for alias)
    en_name = pick_alt(alts, "en") or name

    # Slug from local name (which is the display we want)
    slug_basis = local_name
    slug = slugify(slug_basis)
    if not slug:
        slug = slugify(asciiname)

    en_slug = slugify(en_name)
    aliases = []
    if en_slug and en_slug != slug:
        aliases.append(en_slug)

    registry.append({
        "slug": slug,
        "geonameid": geoid,
        "name": local_name,
        "name_en": en_name,
        "asciiname": asciiname,
        "country": cc,
        "country_name": country.get("name", ""),
        "admin1": admin1,
        "region": region,
        "population": pop,
        "lat": round(lat, 4),
        "lng": round(lng, 4),
        "timezone": tz,
        "primary_lang": display_lang,
        "aliases": aliases,
    })

print(f"  {len(registry)} cities in registry ({skipped_no_region} skipped due to region mapping)")

# ---------------------------------------------------------------------------
# Resolve slug collisions
# ---------------------------------------------------------------------------

slug_groups = defaultdict(list)
for c in registry:
    slug_groups[c["slug"]].append(c)

collisions = {s: cs for s, cs in slug_groups.items() if len(cs) > 1}
print(f"\nSlug collisions: {len(collisions)} slugs shared by multiple cities")

# Disambiguation: keep the highest-population city at the canonical slug.
# Others get country-suffixed slug.
for slug, cities in collisions.items():
    cities.sort(key=lambda c: -c["population"])
    keeper = cities[0]
    for c in cities[1:]:
        new_slug = f"{slug}-{c['country'].lower()}"
        # Check that new_slug is also unique (rare double collision, e.g., two Cambridges in US states)
        if new_slug in slug_groups and slug_groups[new_slug] and slug_groups[new_slug] != [c]:
            new_slug = f"{slug}-{c['country'].lower()}-{c['admin1'].lower()}"
        # Move old slug into aliases
        c["aliases"] = [slug] + c["aliases"]
        c["slug"] = new_slug

# Re-check
slug_groups = defaultdict(list)
for c in registry:
    slug_groups[c["slug"]].append(c)
remaining = {s: cs for s, cs in slug_groups.items() if len(cs) > 1}
print(f"  After disambiguation: {len(remaining)} unresolved collisions")
if remaining:
    for s, cs in list(remaining.items())[:5]:
        print(f"    {s}: {[(c['name'], c['country'], c['admin1']) for c in cs]}")

# ---------------------------------------------------------------------------
# Distribution summary
# ---------------------------------------------------------------------------

reg_count = Counter(c["region"] for c in registry)
print("\nRegistry distribution by region:")
for r, n in reg_count.most_common():
    pct = 100 * n / len(registry)
    print(f"  {r}: {n:>5d}  ({pct:5.1f}%)")

# ---------------------------------------------------------------------------
# Sample existing-32 reconciliation preview
# ---------------------------------------------------------------------------

print("\nReconciliation check — slugs for cities we already activated:")
existing_check = [
    ("Munich", "DE"), ("Vienna", "AT"), ("Cologne", "DE"), ("Hamburg", "DE"),
    ("Helsinki", "FI"), ("Amsterdam", "NL"), ("Berlin", "DE"), ("Tallinn", "EE"),
    ("Zug", "CH"), ("Lübeck", "DE"), ("Barcelona", "ES"),
    ("Seattle", "US"), ("Vancouver", "CA"), ("Montréal", "CA"), ("Portland", "US"),
    ("Curitiba", "BR"), ("Medellín", "CO"), ("San José", "CR"),
    ("Singapore", "SG"), ("Seoul", "KR"), ("Taipei", "TW"), ("Tokyo", "JP"),
    ("Melbourne", "AU"), ("Auckland", "NZ"), ("Kuala Lumpur", "MY"),
    ("Cape Town", "ZA"), ("Kigali", "RW"), ("Nairobi", "KE"), ("Lagos", "NG"), ("Accra", "GH"),
    ("Casablanca", "MA"), ("Marrakech", "MA"), ("Muscat", "OM"), ("Amman", "JO"), ("Beirut", "LB"),
]
def normalize_for_match(s):
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return s.lower()

for target_name, target_cc in existing_check:
    target_norm = normalize_for_match(target_name)
    hits = [c for c in registry if c["country"] == target_cc and (
        normalize_for_match(c["name_en"]) == target_norm
        or normalize_for_match(c["name"]) == target_norm
        or normalize_for_match(c["asciiname"]) == target_norm
        or normalize_for_match(c.get("asciiname", "")) == target_norm.replace("é", "e").replace("ó", "o")
    )]
    if hits:
        hits.sort(key=lambda c: -c["population"])
        h = hits[0]
        aliases_str = f"  aliases={h['aliases']}" if h["aliases"] else ""
        print(f"  {target_name:14s} ({target_cc}) -> slug={h['slug']:20s} name={h['name'][:30]}{aliases_str}")
    else:
        print(f"  {target_name:14s} ({target_cc}) -> NOT FOUND")

# ---------------------------------------------------------------------------
# Output cities.yaml + regions.yaml
# ---------------------------------------------------------------------------

# Sort by region then slug
registry.sort(key=lambda c: (c["region"], c["slug"]))

print("\nWriting outputs...")

# YAML
with open(OUT_DIR / "cities.yaml", "w", encoding="utf-8") as f:
    yaml.safe_dump(
        registry,
        f,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
    )
print(f"  {OUT_DIR / 'cities.yaml'} ({(OUT_DIR / 'cities.yaml').stat().st_size:,} bytes)")

# Compact JSON for fast machine load
import json
with open(OUT_DIR / "cities.json", "w", encoding="utf-8") as f:
    json.dump(registry, f, ensure_ascii=False, separators=(",", ":"))
print(f"  {OUT_DIR / 'cities.json'} ({(OUT_DIR / 'cities.json').stat().st_size:,} bytes)")

# Per-region split (handy)
regions_dir = OUT_DIR / "by-region"
regions_dir.mkdir(exist_ok=True)
for r in set(c["region"] for c in registry):
    subset = [c for c in registry if c["region"] == r]
    with open(regions_dir / f"{r}.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(subset, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
    print(f"  {regions_dir / f'{r}.yaml'}: {len(subset)} cities")

# Regions summary
regions_summary = {
    "regions": {
        r: {
            "name": r.upper(),
            "city_count": reg_count[r],
        } for r in reg_count
    },
    "total_cities": len(registry),
    "source": "GeoNames cities15000 (CC-BY-4.0)",
    "built_with": "Commons-Engineering/cities-registry",
}
with open(OUT_DIR / "regions.yaml", "w", encoding="utf-8") as f:
    yaml.safe_dump(regions_summary, f, allow_unicode=True, sort_keys=False)
print(f"  {OUT_DIR / 'regions.yaml'}")

print("\nDone.")
