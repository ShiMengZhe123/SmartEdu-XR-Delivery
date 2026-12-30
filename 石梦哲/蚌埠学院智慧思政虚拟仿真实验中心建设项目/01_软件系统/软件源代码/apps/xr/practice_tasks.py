"""Operation steps for independently authored gallery practices."""

import math
from dataclasses import asdict, dataclass

from .practice_catalog import ACTIVITIES, Activity
from .practice_closeout_lessons import CLOSEOUT_LESSONS
from .practice_lessons import LESSONS


@dataclass(frozen=True)
class Task(Activity):
    checkpoint: str
    mode: str
    correction: str

    @property
    def steps(self):
        return (
            ("observe", self.checkpoint),
            ("identify", self.question),
            ("restore", "在播放器中按「停止并复原」，核对展项回到初始状态。"),
        )


TASKS = tuple(Task(
    id=key, scene=scene, category=category, title=title, clip=clip, goal=goal,
    observe=checkpoint, question=question, options=options, correct=correct, feedback=feedback,
    checkpoint=checkpoint, mode=mode, correction=correction,
) for key, scene, category, title, clip, goal, checkpoint, mode, question, options, correct,
      feedback, correction in LESSONS + CLOSEOUT_LESSONS)


@dataclass(frozen=True)
class ObjectiveTask(Task):
    """Check the observed state against the published asset's clip duration."""


OBJECTIVE_CHECKPOINTS = {
    "book-binding": ("mid", "播放翻页后，在时间轴中段暂停，辨认活动页、书脊与承托。"),
    "printing-press": ("mid", "播放手动印刷机，在压印动作中段暂停，比较活动压印件和固定承印面。"),
    "spirit-exhibit": ("end", "从起始状态完整播放一轮空间分层，再对照展项的空间层级。"),
    "industry-cycle": ("end", "关闭循环，从起始状态播放到演示完成，核对工位动作与复位。"),
    "robot-handling": ("slow", "调到 0.5 倍速，播放至五分之一以上，观察取件和转运的接触位置。"),
    "satellite-panel": ("mid", "播放展开后，在展开中段暂停，核对连接处和帆板的相对姿态。"),
    "joinery-fit": ("mid", "播放装配后，在装配中段暂停，核对榫头、卯口及两件的相对方向。"),
    "weaving-operation": ("end", "关闭循环，完整播放一次织造动作，比较交织前后的部件位置。"),
    "court-evidence": ("end", "完整播放法庭材料展示，跟踪材料出现、进入展示到结束的顺序。"),
    "classroom-display": ("mid", "实际播放课件展示，暂停后用时间轴回看中段，定位错过的内容。"),
    "greenhouse-ventilation": ("end", "完整播放窗扇从关闭到开启，核对窗扇留出的通风开口。"),
    "irrigation-branches": ("end", "完整播放输水示意，沿实际画面辨认主渠通向不同田床的支路。"),
    "pottery-fragment": ("mid", "播放陶片合拢后在时间轴中段暂停，比较断口接近时的轮廓与器壁弧度。"),
    "waterwheel-transfer": ("slow", "调到 0.5 倍速，从侧面播放至五分之一以上，检查叶片如何带动轮轴。"),
}

OBJECTIVE_TASKS = tuple(
    ObjectiveTask(
        **asdict(activity), mode=OBJECTIVE_CHECKPOINTS[activity.id][0],
        checkpoint=OBJECTIVE_CHECKPOINTS[activity.id][1],
        correction="判断有误，请重新对照本项动画的结构和观察提示。",
    )
    for activity in ACTIVITIES
)
MOTION_TASKS = OBJECTIVE_TASKS + TASKS
MOTION_BY_ID = {task.id: task for task in MOTION_TASKS}
PLAYBACK_FIELDS = ("object", "clip", "seconds", "duration", "status", "speed", "played", "restored", "finished",
                   "continuous")


def assess_step(task, step, payload, *, authored_duration=None):
    if step == "identify":
        passed = payload.get("answer") == str(task.correct)
        return passed, task.feedback if passed else task.correction

    if payload.get("clip") != task.clip or payload.get("object") != "base-scene":
        return False, "请在播放器中选择本练习指定的动画片段。"
    try:
        seconds, duration, speed = (
            float(payload[key]) for key in ("seconds", "duration", "speed")
        )
    except (KeyError, TypeError, ValueError, OverflowError):
        return False, "播放器还未提供可核对的状态。"
    if not all(map(math.isfinite, (seconds, duration, speed))) or not 0 <= seconds <= duration or duration <= 0:
        return False, "播放器还未提供可核对的状态。"
    if isinstance(task, ObjectiveTask):
        if (type(authored_duration) not in (int, float) or not math.isfinite(authored_duration)
                or authored_duration <= 0 or abs(duration - authored_duration) > .065):
            return False, "播放时长与本练习的模型清单不一致，请重新加载场景。"
        if step == "observe" and payload.get("played") != "1":
            return False, "请实际播放本展项，再按观察步骤操作。"
        if step == "observe" and task.mode in ("end", "slow") and payload.get("continuous") != "1":
            return False, "请停止并复原后，从起始位置连续播放，不要用时间轴跳过动作。"
    if step == "restore":
        passed = payload.get("status") == "stopped" and seconds == 0 and payload.get("restored") == "1"
        return passed, "已复原并保存学习记录。" if passed else "请先在播放器中停止并复原。"

    fraction = seconds / duration
    mode = getattr(task, "mode", "play")
    if mode == "end":
        passed = fraction >= .98 and payload.get("finished") == "1"
    elif mode == "mid":
        passed = payload.get("status") == "paused" and .35 <= fraction <= .65
    elif mode == "slow":
        passed = speed == .5 and fraction >= .2 and payload.get("played") == "1"
    else:
        passed = fraction >= .15 and payload.get("played") == "1"
    return passed, "已核对操作，可以继续作答。" if passed else "尚未达到本步要求。请按提示操作播放器后重新核对。"
