"""Evidence-based gallery exercises using published boards or hotspot text."""

from dataclasses import dataclass

from .practice_catalog import Activity
from .practice_source_lessons import SOURCE_LESSONS


@dataclass(frozen=True)
class SourceTask(Activity):
    sources: tuple
    ordered: bool

    @property
    def steps(self):
        return (
            ("sources", self.observe),
            ("identify", self.question),
        )


SOURCE_TASKS = tuple(
    SourceTask(id=f"{scene}-{key}", scene=scene, title=title,
               category="课堂研习" if scene == "008" else "展陈研习", clip="", goal=goal,
               observe=instruction, question=question, options=options, correct=correct,
               feedback=feedback, sources=sources, ordered=ordered)
    for scene, key, title, goal, instruction, sources, ordered, question, options, correct, feedback
    in SOURCE_LESSONS
)


def source_items(task, scene):
    if task.scene == "008":
        numbers = {f"se-scene-008-topic-{n:02}": n for n in range(1, 9)}
    elif task.scene == "001":
        numbers = {row["id"]: int(row["id"].split("-")[1]) for row in scene.definition["hotspots"]
                   if row["id"].startswith("board-")}
    else:
        numbers = {f"se-scene-{task.scene}-topic-{n:02}": n for n in range(1, 25)}
    return {
        numbers[hotspot["id"]]: hotspot
        for hotspot in scene.definition.get("hotspots", [])
        if hotspot["id"] in numbers and numbers[hotspot["id"]] in task.sources
    }


def assess_source_step(task, step, data):
    if step == "identify":
        if data.get("answer") == str(task.correct):
            return True, task.feedback
        return False, "判断还需复核。请对照两份材料，找出能够直接支持结论的线索。"
    selected = [data.get("source_first"), data.get("source_second")]
    expected = [str(number) for number in task.sources[:2]]
    accepted = selected == expected or (not task.ordered and selected == expected[::-1])
    return (True, "材料已核对，请继续完成情景判断。") if accepted else (
        False, "材料组合或顺序有误。根据本题的观察要求重新查阅并登记。"
    )
