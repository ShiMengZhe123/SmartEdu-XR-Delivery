"""Independent exhibits derived from the maintained Maya exports."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TeachingModel:
    scene: str
    roots: tuple[str, ...]
    clips: tuple[str, ...]
    observations: tuple[tuple[str, str], ...]


MODELS = {
    "archive-preservation": TeachingModel(
        "001", ("ASSET_OPEN_BOOK",), ("book_page_turn",),
        (("ASSET_OPEN_BOOK", "比较书的承托与活动纸页。"), ("ADV_BookLeaf", "将时间轴停在中段，辨认页片转轴。")),
    ),
    "press-transmission": TeachingModel(
        "002", ("CommunicationAndLight",), ("printing_press",),
        (("ADV_PressLeverAxis", "沿手动输入轴观察运动。"), ("PressPlate_0939", "对照压印阶段与固定工作端。")),
    ),
    "long-march-route": TeachingModel(
        "003", ("LH_003_march",), ("wing_003_march",),
        (("LH_003_march", "俯视辨认示意路线。"), ("LH_003_march_slider", "跟踪引导滑块，记录先后次序及未能证明的信息。")),
    ),
    "spirit-evidence": TeachingModel(
        "003", tuple(f"SpiritAlcove{index}" for index in range(1, 7)), ("spirit_exhibit_layers",),
        (("SpiritAlcove1", "记录第一处展项的结构。"), ("SpiritAlcove6", "比较末段展项，用原文另行核查事件。")),
    ),
    "industry-reform": TeachingModel(
        "004", ("IndustrialWorkcell",), ("machine_cycle",),
        (("MachineSpindle_0755", "辨认主轴工作端。"), ("ToolingTray_0756", "对照托盘在工作与复位时的位置。")),
    ),
    "rail-modernization": TeachingModel(
        "004", ("LH_004_rail",), ("wing_004_rail",),
        (("LH_004_rail", "对照轨道与车体。"), ("LH_004_rail_axle_1", "从侧面查看轮轴与轨道的接触关系。")),
    ),
    "national-rejuvenation": TeachingModel(
        "005", ("OrbitalStation",), ("satellite_deploy",),
        (("OrbitalStation", "对照整体与太阳翼机构。"), ("ADV_OrbitalStation_Panel0", "跟踪帆板铰接处的转动。")),
    ),
    "automation": TeachingModel(
        "005", ("RobotCell",), ("robot_pick_place",),
        (("ADV_ArmJoint0", "辨认运动机构及关节接续。"), ("ADV_TrainingWorkpiece_025", "慢放时跟踪工件交接。")),
    ),
    "timber-craft": TeachingModel(
        "006", ("JoineryWorkshop",), ("mortise_tenon_assembly",),
        (("ADV_MortiseTenon", "观察榫头进入的方向。"), ("MortiseCheek_0963", "对照固定部件与活动部件。")),
    ),
    "textile-craft": TeachingModel(
        "006", ("LH_006_weaving",), ("wing_006_weaving",),
        (("LH_WarpThread_030", "辨认沿织机排列的经线。"), ("LH_006_weaving_shuttle", "跟踪梭子横向移动。")),
    ),
    "court-evidence": TeachingModel(
        "007", ("Courtroom",), ("case_evidence",),
        (("Courtroom", "辨认课堂模拟法庭各方的位置。"), ("ADV_case_evidence_Guide", "观察材料展示顺序，判断事实时另查材料出处。")),
    ),
    "guardian-rules": TeachingModel(
        "007", ("LH_007_privacy",), ("wing_007_privacy",),
        (("LH_007_privacy_signal", "追踪信息发送路径。"), ("ADV_PrivacyTerminal_224", "讨论此设备完成指定校园事务所需的最少字段。")),
    ),
    "rural-water": TeachingModel(
        "009", ("LH_irrigation",), ("rv_irrigation",),
        (("LH_irrigation", "俯视辨清主渠、分支与服务地块。"), ("LH_flow", "沿流向核对支路与田床的关系。")),
    ),
    "greenhouse": TeachingModel(
        "009", ("Greenhouse",), ("greenhouse_vent",),
        (("Greenhouse", "观察棚体与通风设施。"), ("ADV_GlazedVent", "截取开窗中段与关闭两种状态，对照空气交换开口。")),
    ),
    "huai-river-culture": TeachingModel(
        "010", ("LH_sherds",), ("lh_sherds",),
        (("LH_shard_1", "辨认陶片断口和弧度。"), ("LH_shard_3", "比较两件碎片的接合线索，记录不确定性。")),
    ),
    "anhui-technology": TeachingModel(
        "005", ("LH_005_timeline",), ("wing_005_timeline",),
        (("LH_005_timeline", "从科技长廊读出专题的组织顺序。"), ("LH_005_timeline_slider", "沿示意时间轴比较不同取证阶段。")),
    ),
    "anhui-xiaogang": TeachingModel(
        "004", ("LH_004_xiaogang",), ("wing_004_xiaogang",),
        (("LH_004_xiaogang_level_0", "观察模拟田块的整体安排。"), ("LH_004_xiaogang_level_2", "比较聚落与通行，再用外部史料核查实际历史。")),
    ),
    "anhui-dabie": TeachingModel(
        "002", ("LH_002_dabie",), ("wing_002_dabie",),
        (("LH_002_dabie_level_0", "区分三维沙盘中的地形层。"), ("REFINE_002_Revolution_dabie_FieldCompass", "比较测向工具、展陈与原始历史材料的用途。")),
    ),
    "anhui-liuchixiang": TeachingModel(
        "006", ("LH_006_liuchixiang",), (),
        (("ADV_StoneLane_174", "沿示意铺面找出共同通行空间。"), ("ADV_GreyBrickWall_175", "参照院墙讨论相邻边界和协商范围。")),
    ),
    "anhui-jianghuai": TeachingModel(
        "010", ("HuaiNavigation",), ("huai_river_flow",),
        (("HuaiNavigation", "观察水面与传统运输工具的关系。"), ("ADV_RiverBoat", "从侧面辨认舟船骨架和桨的位置。")),
    ),
}

# Each independent model retains its normal exercise link. Topic pages use focused exhibits with their own source scopes.
TOPIC_MODELS = {
    "technology": ("anhui-technology", "automation"),
    "xiaogang": ("anhui-xiaogang",),
    "dabie": ("anhui-dabie",),
    "rural": ("rural-water", "greenhouse"),
    "liuchixiang": ("anhui-liuchixiang",),
    "jianghuai": ("anhui-jianghuai", "huai-river-culture"),
}
