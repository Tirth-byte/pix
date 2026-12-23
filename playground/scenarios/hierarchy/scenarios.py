import pix as px

from ..common import Scenario, hierarchy_signature, verify_hierarchy


def build(dataset):
    nodes = dataset["nodes"]
    return px.hierarchy(
        ids=[row["id"] for row in nodes], labels=[row["label"] for row in nodes],
        parents=[row["parent"] for row in nodes], values=[row["value"] for row in nodes],
        type=dataset["chart_type"], title=dataset["title"], subtitle=dataset["subtitle"],
        value_format=dataset.get("value_format", "{:,.0f}"), **dataset.get("options", {}),
    )


SCENARIOS = [
    Scenario("04", "Company Budget Treemap", "hierarchy", "scenario_04_company_budget.json",
             "Synthetic department and subdepartment budget allocation.",
             build, verify_hierarchy, hierarchy_signature),
    Scenario("05", "Computer Storage Treemap", "hierarchy", "scenario_05_computer_storage.json",
             "Synthetic storage allocation with a dominant category and tiny leaves.",
             build, verify_hierarchy, hierarchy_signature),
    Scenario("06", "Organization Sunburst", "hierarchy", "scenario_06_organization.json",
             "Synthetic multi-level organization with varied branch sizes.",
             build, verify_hierarchy, hierarchy_signature),
    Scenario("07", "Product Portfolio Sunburst", "hierarchy", "scenario_07_product_portfolio.json",
             "Synthetic division/category/product revenue with long labels.",
             build, verify_hierarchy, hierarchy_signature),
]

