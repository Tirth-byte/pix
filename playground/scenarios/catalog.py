from .flow import SCENARIOS as FLOW
from .geographic import SCENARIOS as GEOGRAPHIC
from .hierarchy import SCENARIOS as HIERARCHY

SCENARIOS = sorted(FLOW + HIERARCHY + GEOGRAPHIC, key=lambda scenario: scenario.id)

