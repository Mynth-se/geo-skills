# Entity map

One static page that states who the brand is in plain, verifiable facts: what it is, company facts, key facts with sources, products, people, the terms it uses with definitions, customers cleared for naming, corrections to outdated figures, and links to its profiles. With matching JSON-LD.

Why it works: engines otherwise piece the brand together from scattered and sometimes outdated pages. The entity map gives them one current, quotable source, and the corrections section pushes back on old figures where an engine looks for facts. In Mynth's own tests, publishing one increased citations of the brand's domain.

1. Generate from the ground truth: `python3 skills/geo-entity-map/scripts/entity_map.py --facts facts.json --out entity-map.html`.
2. Restyle to fit the site; keep the static HTML.
3. Publish at `/entity-map` or `/about/facts`, link from the footer and the About page, add to the sitemap and llms.txt.
4. Validate the schema, note the date in the findings log, compare domain citations over the next weekly runs.
5. Update it the same day a fact changes.
