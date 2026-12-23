import pix as px

from ..common import Scenario, flow_signature, verify_flow


def build(dataset):
    edges = dataset["edges"]
    options = dataset.get("options", {})
    return px.flow(
        sources=[row["source"] for row in edges],
        targets=[row["target"] for row in edges],
        values=[row["value"] for row in edges],
        title=dataset["title"], subtitle=dataset["subtitle"],
        value_format=dataset.get("value_format", "{:,.0f}"), **options,
    )


SCENARIOS = [
    Scenario("01", "Business Revenue Flow", "flow", "scenario_01_business_revenue.json",
             "Synthetic annual revenue allocation with multiple outgoing branches.",
             build, verify_flow, flow_signature),
    Scenario("02", "Energy Distribution", "flow", "scenario_02_energy_distribution.json",
             "Synthetic multi-stage electricity generation, transmission, and consumption.",
             build, verify_flow, flow_signature),
    Scenario("03", "Complex Website Traffic", "flow", "scenario_03_website_traffic.json",
             "Synthetic acquisition-to-page-to-conversion traffic with unequal routes.",
             build, verify_flow, flow_signature),
]

