# cities-registry

**Open registry of cities ≥100k population worldwide. The geography axis of
the Commons Engineering knowledge graph.**

This registry lists ~6,100 cities globally — every populated place with at
least 100,000 inhabitants. For each city it holds a stable identity (slug),
local-language and international-English names, country and administrative
codes, geographic coordinates, population, timezone, and the cloudsters
federation region it belongs to.

The registry is the **provisioning source** for federation nodes. Each city
in the registry is eligible to receive a sovereign Commons OS Instance
(`{slug}.o`) in its region's GitHub Organisation. The registry itself does
not render anything — it is data infrastructure.

## Why this exists

A Knowledge Graph that the federation maintains has four structural
dimensions:

| Dimension | Approximate cardinality | Repo home |
|---|---|---|
| **Patterns** | ~100,000 | `commons-engineering/...` |
| **Regions** | 5 | `cloudsters-{REGION}/{region}.o` |
| **Cities** | ~6,000 (≥100k pop) | This registry |
| **Organisations** | ~400,000 (≥250 employees) | Future registry |

For the federation to act as Universal Basic Potential, every city must be
addressable from day one — even before any local steward has shown up.
This registry is that address layer for the Urban dimension.

## How to use it

### Read it

The canonical artefacts are:

| File | Format | Use |
|---|---|---|
| `cities.yaml` | YAML, sorted by region then slug | Human-readable master list |
| `cities.json` | JSON, compact, same data | Machine consumption |
| `by-region/{region}.yaml` | YAML per region | Region-scoped subsets |
| `regions.yaml` | YAML | Region summary and city counts |

Each city record:

```yaml
- slug: muenchen                           # canonical URL-safe slug
  geonameid: '2867714'                     # GeoNames stable id
  name: München                            # local display name
  name_en: Munich                          # English exonym
  asciiname: Munich                        # GeoNames ASCII form
  country: DE
  country_name: Germany
  admin1: '02'
  region: europe                           # cloudsters region
  population: 1505005
  lat: 48.1374
  lng: 11.5755
  timezone: Europe/Berlin
  primary_lang: de
  aliases:                                 # redirect-from slugs
    - munich
```

### Rebuild it

```bash
# Download fresh GeoNames source data (cities15000, alternateNamesV2, countryInfo)
python build-registry.py
```

The script is deterministic given the same GeoNames snapshot.

## Slug convention

Slugs follow the **A-mixed** rule decided in the federation:

| Country language | Slug source | Example |
|---|---|---|
| Single Latin-script language (German, French, Spanish, …) | Local form, ASCII-fied | `muenchen`, `wien`, `koeln` |
| Multi-lingual with English in official list (ZA, IN, NG, …) | English form | `cape-town`, `mumbai`, `lagos` |
| Non-Latin-only (Japan, China, Russia, Egypt, …) | Standard romanisation (GeoNames asciiname) | `tokyo`, `beijing`, `moscow`, `cairo` |

**English aliases** are stored alongside as redirect targets — so
`munich.cloudsters.net` redirects to `muenchen.cloudsters.net`.

Slug collisions (Cambridge UK + US, Birmingham UK + AL, …) are disambiguated
by appending the country code (and, in rare cases, admin1 region code). The
older / higher-population city keeps the unsuffixed slug.

## Federation regions

Five Regions, each containing a portion of the ~6,000 cities:

| Region | Cities | Share |
|---|---|---|
| asia-pacific | 2,593 | 42.5% |
| americas | 1,331 | 21.8% |
| europe | 967 | 15.9% |
| africa | 641 | 10.5% |
| mena | 562 | 9.2% |

MENA is defined as North Africa + Middle East + Turkey: country codes DZ,
BH, EG, IR, IQ, IL, JO, KW, LB, LY, MA, OM, PS, QA, SA, SY, TN, TR, AE, YE.
All other African countries (including Sahel countries) are in `africa`.

## License and attribution

This registry is licensed **CC-BY-SA-4.0**.

Source data is **GeoNames** ([geonames.org](https://www.geonames.org)),
licensed CC-BY-4.0. We add:

- A consistent cloudsters region assignment
- Slug derivation per the A-mixed rule
- English-alias generation
- Federation exception list (e.g., Zug, kept despite pop <100k)

Attribution to GeoNames must be preserved when this registry is used or
redistributed.

## Companion repositories

| Repo | Role |
|---|---|
| `cloudsters-{REGION}` (5 orgs) | Where city `.o` Instances live by default |
| `cloudsters-LUEBECK`, `cloudsters-BERLIN` | Cities that graduated to their own GitHub Org |
| `Commons-Engineering/commons-os-{0..5}` | The orbital fork chain that city `.o`s fork from |
| `Commons-Engineering/lighthouses` | Commons-scoring pipeline (subset of cities being evaluated for Lighthouse engagement) |

## Stewardship

The registry is maintained by the cloudsters federation as a public good.
Issues, corrections, and additions (cities below the 100k threshold that are
federation-relevant) are welcomed via PR.
