from collections import defaultdict
from heapq import heapify, heappop, heappush


class CycleError(ValueError):
    pass


class PrerequisiteGraph:
    def __init__(self, skill_ids, edges):
        self.parents = {skill_id: set() for skill_id in skill_ids}
        self.children = defaultdict(set)
        for prerequisite, skill in edges:
            self.parents[skill].add(prerequisite)
            self.children[prerequisite].add(skill)

    def topological_sort(self, priorities=None):
        """Use Kahn's algorithm. Among ready skills prefer higher priority, then skill ID."""
        priorities = priorities or {}
        remaining = {skill: len(parents) for skill, parents in self.parents.items()}
        ready = [(-priorities.get(skill, 0), skill) for skill, count in remaining.items() if count == 0]
        heapify(ready)
        ordered = []
        while ready:
            _priority, skill = heappop(ready)
            ordered.append(skill)
            for child in self.children[skill]:
                remaining[child] -= 1
                if remaining[child] == 0:
                    heappush(ready, (-priorities.get(child, 0), child))
        if len(ordered) != len(self.parents):
            raise CycleError("The skill prerequisites contain a cycle.")
        return ordered

    def has_cycle(self):
        try:
            self.topological_sort()
        except CycleError:
            return True
        return False
