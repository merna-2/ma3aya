from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil

from app.gap import SkillData
from app.prerequisite_graph import PrerequisiteGraph


@dataclass(frozen=True)
class PlannedSkill:
    skill_id: str
    required_level: int
    priority: float
    target_date: date


class RoadmapGenerator:
    def generate(self, data: SkillData, start: date, hours_per_week: int, deadline: date | None = None):
        graph = PrerequisiteGraph(data.skills, data.edges)
        graph.topological_sort()  # Validate the complete taxonomy before using a subset.
        needed = {
            skill: level for skill, (level, _demand) in data.requirements_for_student().items()
            if data.levels.get(skill, 0) < level
        }

        # Recursively include foundational prerequisites the student has yet to demonstrate.
        pending = list(needed)
        while pending:
            skill = pending.pop()
            for prerequisite in graph.parents[skill]:
                if prerequisite not in needed and data.levels.get(prerequisite, 0) < 1:
                    needed[prerequisite] = 1
                    pending.append(prerequisite)

        edges = [(parent, child) for parent, child in data.edges if parent in needed and child in needed]
        planned_graph = PrerequisiteGraph(needed, edges)
        priorities = {
            skill: data.item(skill, level, data.demands.get(skill, (level, 0))[1]).priority
            for skill, level in needed.items()
        }

        def learning_hours(skill):
            return data.skills[skill].estimated_hours * (needed[skill] - data.levels.get(skill, 0))

        order = planned_graph.topological_sort(priorities)
        if deadline:
            budget = (deadline - start).days * hours_per_week / 7
            # Prefer skills that fit by the requested date, including their unlearned prerequisites.
            for skill in order:
                required = {skill}
                ancestors = list(planned_graph.parents[skill])
                while ancestors:
                    parent = ancestors.pop()
                    if parent not in required:
                        required.add(parent)
                        ancestors.extend(planned_graph.parents[parent])
                if sum(learning_hours(item) for item in required) > budget:
                    priorities[skill] -= 1
            order = planned_graph.topological_sort(priorities)

        plan = []
        total_hours = 0
        for skill in order:
            total_hours += learning_hours(skill)
            due_date = start + timedelta(days=ceil(total_hours * 7 / hours_per_week))
            priority = data.item(skill, needed[skill], data.demands.get(skill, (needed[skill], 0))[1]).priority
            plan.append(PlannedSkill(skill, needed[skill], priority, due_date))
        return plan
