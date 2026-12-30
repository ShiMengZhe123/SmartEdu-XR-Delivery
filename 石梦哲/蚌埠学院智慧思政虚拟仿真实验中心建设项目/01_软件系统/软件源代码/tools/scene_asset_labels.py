"""Author-facing Chinese labels for the stable delivery export keys."""
import re

TITLES = (
    "党史教育展馆", "革命历史纪念馆", "中国精神谱系馆", "改革开放成就馆",
    "科技创新实践馆", "中华文化传承馆", "法治教育展馆", "沉浸式思政课堂",
    "乡村振兴实践馆", "地方历史文化馆",
)
LABELS = {
    "Full": "完整场景", "Architecture": "建筑结构", "Exhibition": "展陈组合",
    "Central": "主题展区组合", "TeachingBoards": "中文教学展板组合",
    "floor": "地面", "walls": "墙体", "ceiling": "吊顶",
    "foyer-feature": "主题序厅", "open-book": "层叠书页装置", "digital-console": "数字触控台",
    "V3_BookCase": "线装书展柜", "V3_ScrollCase": "文献卷轴展柜",
    "V3_ModelCase": "纪念建筑展柜", "V3_PotteryCase": "主题器皿展柜",
    "MeetingRoom": "历史会议室", "BrickLane": "青砖历史街巷", "Documents": "档案文献展柜",
    "CommunicationAndLight": "油灯电台与印刷设备展柜", "MemorialRelief": "纪念浮雕",
    "DigitalStation": "数字互动台", "SpiralLantern": "精神谱系光廊",
    "PeriodHome": "年代家庭生活展区", "TreadleSewing": "脚踏缝纫机",
    "Bicycle": "年代链传动自行车", "IndustrialWorkcell": "工业制造工位",
    "FutureCity": "现代城市交通沙盘", "Spacecraft": "多级火箭结构",
    "OrbitalStation": "空间站舱段与卫星太阳翼", "RobotCell": "机械臂与输送线",
    "RailVehicle": "高铁车头和车厢", "RenewableEnergy": "风电和光伏场站",
    "ResearchBench": "科研工作台", "TimberGateway": "中式门楼和庭院回廊",
    "PorcelainVessels": "青花瓷与陶瓷展柜", "BronzeWare": "青铜礼器展柜",
    "LiteratiStudio": "竹简书卷与文房工作台", "JoineryWorkshop": "木作榫卯与斗拱",
    "Courtroom": "模拟法庭审判席", "PartyBenchL": "原告席", "PartyBenchR": "被告席",
    "ClerkBench": "书记员席", "PublicGallery": "法庭旁听席", "JusticeScales": "法治天平装置",
    "TeachingPodium": "教学讲台与电子白板", "StudentSeats": "三十二席学生桌椅",
    "DiscussionHub": "小组研讨区", "VillageCourt": "乡村院落与公共服务点",
    "Greenhouse": "农业温室", "CropField": "农田果树和灌溉设施",
    "RiverAndPlan": "河道与乡村规划沙盘", "Tractor": "农业拖拉机",
    "Produce": "乡村农产品展柜", "Archaeology": "陶器石器骨器考古展柜",
    "HuaiHistoryWall": "淮河地图和历史展墙", "HuaiTimberHouse": "地方民居和农耕工具",
    "HuaiNavigation": "淮河舟船和桥梁", "BengbuTransport": "蚌埠城市与交通沙盘",
}
ZONES = {"history": "历史发展", "achievement": "建设成就", "special": "专题教育", "digital": "数字互动"}


def display_label(key, boards):
    if key in LABELS:
        return LABELS[key]
    if match := re.fullmatch(r"board_(\d+)", key):
        n = int(match[1])
        return f"展板{n:02d}·{boards[n - 1]['title']}"
    if match := re.fullmatch(r"SpiritAlcove([1-6])", key):
        return ["伟大建党精神", "井冈山与长征精神", "延安与西柏坡精神",
                "雷锋与两弹一星精神", "新时代精神", "人物故事研习"][int(match[1])-1] + "专题展区"
    if match := re.fullmatch(r"zone-(.+)", key):
        return ZONES[match[1]] + "展区"
    if match := re.fullmatch(r"(\w+)-(cabinet|bench)(?:-(\d+))?", key):
        return ZONES[match[1]] + ("展柜" if match[2] == "cabinet" else "座椅") + (match[3] or "")
    raise ValueError(f"No Chinese name for {key}")
