"""Teaching content used by the equipment preparation workspaces."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Ride:
    activity: str
    destination: str


RIDES = (
    Ride("001-congress-record", "founding"),
    Ride("001-ideas-and-organization", "founding"),
    Ride("001-zunyi-chronology", "revolution"),
    Ride("001-resistance-regions", "revolution"),
    Ride("001-state-transition", "construction"),
    Ride("001-reform-policy", "new-era"),
    Ride("001-growth-innovation", "new-era"),
    Ride("002-mobilization-background", "conference"),
    Ride("printing-press", "printing"),
    Ride("002-wing-002-dabie", "dabie"),
    Ride("003-wing-003-march", "march"),
    Ride("003-march-yanan", "yanan"),
    Ride("003-volunteer-case", "volunteer"),
    Ride("004-wing-004-xiaogang", "xiaogang"),
    Ride("004-wing-004-farming", "farming"),
    Ride("005-team-handoff", "manufacturing"),
    Ride("006-tradition-adaptation", "folklore"),
    Ride("007-constitution-map", "constitution"),
    Ride("009-service-route", "services"),
    Ride("010-local-city-history", "city"),
)


@dataclass(frozen=True)
class MotionLesson:
    id: str
    title: str
    purpose: str
    prompt: str
    left: str
    right: str
    answer: str
    rationale: str
    practice: str = ""


MOTION_LESSONS = (
    MotionLesson("oath", "入党宣誓流程认识", "区分正式组织活动与课堂学习。",
                 "查阅正式入党誓词和流程时，应以什么为准？", "活动宣传海报", "党章及党组织发布的流程",
                 "right", "正式文本、适用流程及执行主体应以党章和党组织要求为准。"),
    MotionLesson("party-history", "党的历程时间线", "用来源一致的材料校订事件节点。",
                 "排时间线时，先核对哪组字段？", "事件名称、时间和来源", "图标颜色和字号",
                 "left", "统一检查事件和来源可以减少误把材料发布日期当作事件日期。", "001-zunyi-chronology"),
    MotionLesson("party-quiz", "党史问答与辨析", "区分档案与对档案的解说。",
                 "判断会议背景时，哪一组材料更适合交叉核验？", "互相转载的短文", "不同来源的原始档案与权威年表",
                 "right", "互相转载的文章往往只是同一个来源，需比较不同材料的形成时间和内容。", "002-archives-parallel"),
    MotionLesson("song", "红色歌曲导赏与出处", "为《没有共产党就没有新中国》等歌曲建立导赏资料卡。",
                 "公开展示歌曲录音前，需要核对什么？", "作品、录音版本和公开使用授权", "音量、播放次数和文件名",
                 "left", "歌曲作品及不同录音版本可能涉及不同权利。课堂可以先对照经审核的文字资料做导赏。"),
    MotionLesson("press", "红色印刷工序", "辨认压印环节的传力方向。",
                 "手动印刷机的传力从哪里开始？", "承印面", "手柄输入端",
                 "right", "观察手柄、传动件和压印面，才能用动作顺序解释压力怎样传递。", "printing-press"),
    MotionLesson("message", "历史通信触点", "用结构变化解释线路通断。",
                 "演示中使线路导通的直接动作是哪个？", "移动触点与固定触点接触", "改变演示底台颜色",
                 "left", "触点接触与分离是此模型解释电路通断的关键观察点。", "002-wing-002-signals"),
    MotionLesson("long-march", "长征路线材料辨析", "用路线图提出待查证问题。",
                 "从沙盘估算真实历史里程前，还需要什么？", "比例、地点资料及独立史料", "只需放大沙盘",
                 "left", "路线教学示意可以定位相对关系，实际里程需要可核验比例和史料。", "003-wing-003-march"),
    MotionLesson("reform", "小岗村专题观察", "把教学模型与真实史料作对照。",
                 "模型中的村舍和田块可以直接当作哪类证据？", "展示空间关系的教学示意", "真实村庄尺寸及当年田块的档案",
                 "left", "尺寸和历史事实应由原始资料核对。先记录模型能支持的空间观察。", "004-wing-004-xiaogang"),
    MotionLesson("volunteer", "雷锋精神与志愿服务", "形成可查证的服务复盘。",
                 "哪组资料更能用于复盘服务效果？", "口号数量和海报尺寸", "服务对象、过程和结果",
                 "right", "连贯的服务记录方便比较目标、实际行动和改进方向。", "003-volunteer-case"),
    MotionLesson("water", "乡村灌溉主支渠", "在沙盘里追踪田间来水。",
                 "主渠到田床的用水顺序怎样判断？", "沿流向确认主渠和支渠的连接点", "先看构件颜色，忽略连接",
                 "left", "顺流跟踪连接可以看出支渠如何分配来水。", "irrigation-branches"),
    MotionLesson("rule", "法治学习中的材料核对", "先建立待核查事实与材料的对应关系。",
                 "组织课堂模拟讨论时，判断材料首先依据什么？", "发言者的席位", "材料来源与待核实事实",
                 "right", "席位帮助理解流程。判断事实还需分析材料来源与关联。", "court-evidence"),
)


@dataclass(frozen=True)
class TerrainStop:
    marker: str
    activity: str
    destination: str
    name: str
    instruction: str


TERRAIN = (
    TerrainStop("FIELD", "irrigation-branches", "field", "农田供水路径", "先找到田块，再辨认来水由主渠进入哪一条支渠。"),
    TerrainStop("GREENHOUSE", "greenhouse-ventilation", "greenhouse", "温室设施", "从门口观察屋顶开口和内部种植区，沿着屋顶画出空气通道。"),
    TerrainStop("SERVICES", "009-service-route", "services", "村级公共服务", "观察道路与公共设施的相对位置，标出便利与不便利的两种线路。"),
    TerrainStop("RIVER", "009-rv-water", "river", "河道治理", "辨认水流与岸坡的接触线，观察两侧护岸的形状。"),
)


# Congress numbers and opening years form the teaching index. The activity at
# each stop instructs learners to check a distinct field against conference records.
CONGRESSES = (
    (1921, "一大", "核对会议开幕地和最后阶段的会址，分别记录出处。"),
    (1922, "二大", "查阅大会宣言，区分纲领文本和后人对纲领的概述。"),
    (1923, "三大", "对读大会文献中的合作问题与事件年表。"),
    (1925, "四大", "从大会决议里查找关于组织和工农工作的表述。"),
    (1927, "五大", "整理会前形势、会议议题和会后事件三栏材料。"),
    (1928, "六大", "确认会议举办地及其与当时形势的联系。"),
    (1945, "七大", "比较政治报告题目、党章与历史语境。"),
    (1956, "八大", "区分经济建设议题和舆论概述，摘录依据。"),
    (1969, "九大", "以权威党史区分会议的原始表述与后来的历史评价。"),
    (1973, "十大", "制作大会记录卡，实体资料与叙述资料分别列出。"),
    (1977, "十一大", "将十一大和十一届三中全会分别列入时间线。"),
    (1982, "十二大", "比对大会开幕词与大会报告的表述范围。"),
    (1987, "十三大", "在大会报告查找社会主义初级阶段的有关论述。"),
    (1992, "十四大", "核对大会报告关于经济体制改革目标的表述。"),
    (1997, "十五大", "辨认会议报告原文中的发展目标与理论表述。"),
    (2002, "十六大", "查阅大会报告并用页码记录一项发展议题。"),
    (2007, "十七大", "阅读大会报告，区分目标、原则和工作要求。"),
    (2012, "十八大", "比较报告目录与正文中的发展议题，记录原文所在章节。"),
    (2017, "十九大", "定位大会报告对新时代及主要矛盾的相关论述。"),
    (2022, "二十大", "依据大会报告梳理中国式现代化的相关要求并记录章节。"),
)


PLENUMS = (
    (1978, "十一届三中全会", "把全会公报中的工作重点和改革线索分别摘要，并标明公报出处。"),
    (2013, "十八届三中全会", "对读全会公报和关于全面深化改革的决定，识别文种。"),
    (2021, "十九届六中全会", "根据全会公报核对历史决议的完整标题。"),
    (2024, "二十届三中全会", "在全会公报中查找进一步全面深化改革的主题与任务。"),
)

TIMELINE = tuple(sorted(
    [(year, f"中国共产党全国代表大会·{name}", text) for year, name, text in CONGRESSES]
    + list(PLENUMS)
))
