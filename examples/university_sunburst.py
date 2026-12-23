"""Synthetic university enrollment hierarchy — midnight sunburst."""

from pathlib import Path

import pix as px


OUTPUT = Path(__file__).parents[1] / "outputs"

rows = [
    ("university", None, "Aster University", 0),
    ("engineering", "university", "Engineering", 0),
    ("science", "university", "Sciences", 0),
    ("arts", "university", "Arts & Humanities", 0),
    ("business", "university", "Business", 0),
    ("cs", "engineering", "Computing", 0),
    ("ee", "engineering", "Electrical Engineering", 0),
    ("me", "engineering", "Mechanical Engineering", 0),
    ("bio", "science", "Biological Sciences", 0),
    ("physics", "science", "Physics", 0),
    ("math", "science", "Mathematics", 0),
    ("history", "arts", "History", 0),
    ("languages", "arts", "Languages", 0),
    ("design", "arts", "Design", 0),
    ("management", "business", "Management", 0),
    ("finance", "business", "Finance", 0),
    ("bsc_cs", "cs", "BSc Computer Science", 720),
    ("msc_ai", "cs", "MSc Artificial Intelligence", 310),
    ("beng_ee", "ee", "BEng Electrical", 460),
    ("msc_robotics", "ee", "MSc Robotics", 190),
    ("beng_me", "me", "BEng Mechanical", 510),
    ("bsc_bio", "bio", "BSc Biology", 430),
    ("msc_bio", "bio", "MSc Biotechnology", 170),
    ("bsc_physics", "physics", "BSc Physics", 280),
    ("bsc_math", "math", "BSc Mathematics", 390),
    ("ba_history", "history", "BA History", 260),
    ("ba_languages", "languages", "BA Languages", 310),
    ("bdes", "design", "Bachelor of Design", 360),
    ("bba", "management", "BBA Management", 610),
    ("mba", "management", "MBA", 280),
    ("bcom", "finance", "BCom Finance", 540),
]

chart = px.hierarchy(
    ids=[row[0] for row in rows],
    parents=[row[1] for row in rows],
    labels=[row[2] for row in rows],
    values=[row[3] for row in rows],
    type="sunburst",
    title="Aster University enrollment",
    subtitle="Synthetic student counts by faculty, department, and program",
    value_format=lambda count: f"{count:,.0f}",
    theme="midnight",
    start_angle=90,
    direction="clockwise",
    exterior_labels=True,
)
chart.save(OUTPUT / "university_sunburst.png", dpi=220)
chart.save(OUTPUT / "university_sunburst.svg")
chart.save(OUTPUT / "university_sunburst.pdf")

