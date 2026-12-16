from collections import Counter
from datetime import date

import pytest

from app.gap import SkillData
from app.models import Skill
from app.prerequisite_graph import CycleError, PrerequisiteGraph
from app.roadmap_generator import RoadmapGenerator


def test_topological_sort_orders_ready_skills_by_priority():
    graph = PrerequisiteGraph(
        ["python", "sql", "api", "git"],
        [("python", "api"), ("sql", "api")],
    )
    assert graph.topological_sort({"api": 10, "sql": 3, "python": 2}) == [
        "sql", "python", "api", "git",
    ]
    assert not graph.has_cycle()


def test_cycle_detection_catches_disconnected_cycles():
    graph = PrerequisiteGraph(["a", "b", "unrelated"], [("a", "b"), ("b", "a")])
    assert graph.has_cycle()
    with pytest.raises(CycleError):
        graph.topological_sort()


def test_generator_inserts_prerequisites_and_excludes_learned_skills():
    ids = ["programming", "sql", "api", "git"]
    edges = [("programming", "sql"), ("sql", "api"), ("git", "api")]
    data = SkillData(
        {i: Skill(id=i, name=i, estimated_hours=4) for i in ids},
        {"git": 2},
        {"api": (2, 0.8)},
        edges,
        Counter(parent for parent, _child in edges),
    )
    steps = RoadmapGenerator().generate(data, date(2026, 12, 1), 7)
    assert [step.skill_id for step in steps] == ["programming", "sql", "api"]
    assert [step.required_level for step in steps] == [1, 1, 2]
    assert [step.target_date.day for step in steps] == [5, 9, 17]


def test_generator_can_prioritize_skills_that_fit_the_deadline():
    data = SkillData(
        {
            "long": Skill(id="long", name="Long", estimated_hours=12),
            "short": Skill(id="short", name="Short", estimated_hours=2),
        },
        {}, {"long": (1, 0.9), "short": (1, 0.2)}, [], Counter(),
    )
    generator = RoadmapGenerator()
    start = date(2026, 12, 1)
    assert generator.generate(data, start, 7)[0].skill_id == "long"
    assert generator.generate(data, start, 7, date(2026, 12, 4))[0].skill_id == "short"
