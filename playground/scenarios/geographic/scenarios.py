import pix as px

from ..common import Scenario, map_signature, verify_map


def build(dataset):
    options = dataset.get("options", {})
    return px.map(
        dataset["values"], region="india", kind=dataset.get("kind"),
        title=dataset["title"], subtitle=dataset["subtitle"],
        source=dataset["source"], unit=dataset.get("unit"), **options,
    )


SCENARIOS = [
    Scenario("08", "India State-wise Indicator", "geographic", "scenario_08_india_indicator.json",
             "Synthetic numeric indicator covering all 36 supported state/UT geometries.",
             build, verify_map, map_signature),
    Scenario("09", "India Regional Categories", "geographic", "scenario_09_india_categories.json",
             "Fictional state classifications testing deterministic category colors.",
             build, verify_map, map_signature),
    Scenario("10", "Geographic Edge Cases", "geographic", "scenario_10_geographic_edges.json",
             "Synthetic zeros, missing regions, an outlier, and widely varying values.",
             build, verify_map, map_signature),
]

