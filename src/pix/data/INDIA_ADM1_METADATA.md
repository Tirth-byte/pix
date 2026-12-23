# India ADM1 boundary provenance

- Dataset: geoBoundaries `gbOpen` India ADM1, boundary ID `IND-ADM1-1811400`
- Upstream commit: `wmgeolab/geoBoundaries` commit `9469f09`
- Upstream `boundaryYear` field: `2011` *(note: upstream metadata retains `2011` even though the actual geometry reflects subsequent reorganizations — see Accuracy Notes below)*
- Source data update date: `2023-01-19`
- Build date: `2023-12-12`
- Sources listed by geoBoundaries: DataMeet India community (`https://github.com/datameet/maps`); Election Commission of India
- License: Creative Commons Attribution 2.5 India (`CC BY 2.5 IN`)
- Bundled file: `india_adm1.geojson` (simplified GeoJSON, 36 state/union-territory features, `EPSG:4326`)
- Metadata endpoint: `https://www.geoboundaries.org/api/current/gbOpen/IND/ADM1/`

## Accuracy & area verification notes

Checked in Albers equal-area projection and verified against `EPSG:6933` (projections agree within `0.1 km²`):

- **Feature count:** 36 valid units (28 states + 8 union territories), no duplicate ISO codes.
- **Administrative changes reflected in geometry:**
  - `IN-TG` Telangana (2014 split): `112,082.8 km²` (official GoI: `112,077 km²`, `+0.0%`).
  - `IN-JK` Jammu and Kashmir & `IN-LA` Ladakh (2019 UT reorganization): `54,677.7 km²` + `167,467.2 km²` = `222,144.9 km²` (official erstwhile J&K total: `222,236 km²`, `-0.04%`). External boundaries encompass Aksai Chin and Gilgit-Baltistan/PoK.
  - `IN-DH` Dadra and Nagar Haveli and Daman and Diu (2020 merger): `586.7 km²` (official GoI: `603 km²`, `-2.7%`).
- **Total projected area:** `3,270,068.7 km²` vs upstream unsimplified total `~3,270,090 km²` (`-0.0007%` from simplification) vs official GoI `3,287,263 km²` (`-0.52%`).
- **Units differing from GoI official area by >2%** (29 of 36 are within `±2%`):
  - `IN-AN` Andaman and Nicobar Islands: `7,303.9` vs `8,249 km²` (`-11.5%`, upstream island/coastline coverage)
  - `IN-LD` Lakshadweep: `28.8` vs `32 km²` (`-10.0%`, upstream atoll/simplification; upstream unsimplified `minAreaSqKM = 29.90`)
  - `IN-GJ` Gujarat: `185,149.9` vs `196,024 km²` (`-5.5%`, upstream shoreline/intertidal marsh definition in Rann of Kutch & gulfs)
  - `IN-WB` West Bengal: `85,189.7` vs `88,752 km²` (`-4.0%`, upstream Sundarbans deltaic creek definition)
  - `IN-DH` DNH & DD: `586.7` vs `603 km²` (`-2.7%`)
  - `IN-PY` Puducherry: `501.2` vs `490 km²` (`+2.3%`)
  - `IN-GA` Goa: `3,621.4` vs `3,702 km²` (`-2.2%`)

## Legal & attribution notice

This is a community/open boundary dataset redistributed under **CC BY 2.5 IN**. Attribution to geoBoundaries, DataMeet India, and the Election Commission of India must be retained on redistribution. It is **not** a Survey of India official political-boundary product and has not been independently certified against an official Survey of India vector reference; it must not be represented as legally authoritative.
