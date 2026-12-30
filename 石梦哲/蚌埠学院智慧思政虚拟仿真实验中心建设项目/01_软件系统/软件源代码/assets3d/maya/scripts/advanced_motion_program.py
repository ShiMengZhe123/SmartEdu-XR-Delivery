"""Chinese teaching cues and named Maya motions for all ten curriculum scenes.

Each row has the stable clip ID, Chinese title, exhibit ID, hotspot, teaching
question, motion program, and its optional looping default.
"""

PROGRAM = {
    "001": [
        ("book_page_turn", "书页翻阅", "open-book", "foyer-intro", "观察页片绕书脊转动，比较翻动前后的阅读顺序。", "book", False),
        ("history_timeline", "历史时间轴", "zone-history", "history-overview", "按展板顺序对照历史阶段与证据出处。", "timeline001", False),
        ("document_cabinet_open", "文献展柜开启", "V3_BookCase", "exhibit-documents", "打开防护盖后，区分资料封面、卷册和陈列顺序。", "cabinet", False),
        ("document_open", "历史文献展开", "V3_ScrollCase", "history-document", "观察卷轴展开时的幅面变化，讨论翻阅与保存方式。", "scroll001", False),
        ("history_screen", "历史教学屏", "digital-console", "digital-task", "浏览屏幕的三个学习提示，再选择一个待查问题。", "screen001", False),
        ("guided_gallery", "主题导览", "zone-history", "history-overview", "跟随导览灯线，依次找到人物、事件与资料展项。", "route", False),
    ],
    "002": [
        ("timber_door", "砖木建筑门扇开合", "BrickLane", "002-bricklane", "观察门轴、门框与净通行宽度的关系。", "door", False),
        ("oil_lamp", "油灯光效", "CommunicationAndLight", "002-communicationandlight", "比较油灯点亮和熄灭时灯芯的位置与亮度变化。", "flame", True),
        ("printing_press", "印刷设备压印", "CommunicationAndLight", "002-communicationandlight", "观察手柄、压板和底台的机械运动顺序。", "press", False),
        ("historic_map_route", "历史地图路线", "MeetingRoom", "002-meetingroom", "路线属于教学示意。先看图例，再记录各节点的方向关系。", "map002", False),
        ("archive_open", "档案展开", "Documents", "002-documents", "翻开卷册后，辨认封面、页片和文献记录位置。", "book", False),
        ("memorial_guide", "纪念馆场景导览", "MemorialRelief", "002-memorialrelief", "按地面导览灯次序观察纪念展区与会议空间。", "route", False),
    ],
    "003": [
        ("spirit_network", "精神谱系知识网络", "SpiralLantern", "003-spirallantern", "依次辨认中心关系图的节点，结合专题材料说明关联。", "network", False),
        ("spirit_exhibit_layers", "专题展墙分层", "SpiritAlcove1", "003-spiritalcove1", "分别观察专题题签、正文与支撑构件。", "alcoves", False),
        ("spirit_lighting", "主题灯光切换", "SpiralLantern", "003-spirallantern", "比较灯带亮起前后展件阅读重点的变化。", "lantern", False),
        ("spirit_story", "人物故事导读", "DigitalStation", "003-digitalstation", "依次阅读情境、行动和出处三项提示，使用可追溯材料整理故事。", "screen", False),
    ],
    "004": [
        ("bicycle_drive", "自行车传动", "Bicycle", "004-bicycle", "对比前后轮轴和链轮转向，找出动力传递路径。", "bicycle", True),
        ("sewing_motion", "脚踏缝纫机运动", "TreadleSewing", "004-treadlesewing", "观察踏板、飞轮与针杆的往复关系。", "sewing", True),
        ("machine_cycle", "工业机床加工示意", "IndustrialWorkcell", "004-industrialworkcell", "比较夹紧、加工行程和复位三步。", "spindle", False),
        ("vehicle_route", "城市车辆路径", "FutureCity", "004-futurecity", "对照同一沙盘上的道路与市区通行路线。", "road", True),
        ("reform_rail", "铁路交通演进", "FutureCity", "004-futurecity", "观察沙盘铁路与公路各自的通行路线。模型为示意比例。", "mini_train", True),
        ("city_growth", "城市建筑发展", "FutureCity", "004-futurecity", "观察楼群高度和公共空间的空间层次变化。", "city", False),
        ("city_lighting", "城市沙盘昼夜", "FutureCity", "004-futurecity", "对比交通节点与街区在昼夜环境下的视觉重点。", "night", False),
        ("housing_comparison", "年代生活对照", "PeriodHome", "004-periodhome", "依次观察电视、收音机与固定电话，比较获取信息的方式。", "period", False),
    ],
    "005": [
        ("satellite_deploy", "卫星帆板展开", "OrbitalStation", "005-orbitalstation", "观察帆板绕两侧铰轴打开，辨认收拢状态与工作状态。", "solar", False),
        ("satellite_disassembly", "航天器拆解与复原", "OrbitalStation", "005-orbitalstation", "分离舱段、对接环和天线进行观察，停止即可回到装配状态。", "orbit_explode", False),
        ("satellite_antenna", "航天器天线转向", "OrbitalStation", "005-orbitalstation", "观察转向角和工作覆盖方向的关系。", "antenna", False),
        ("rocket_stages", "火箭分段结构", "Spacecraft", "005-spacecraft", "区分头部整流罩、级间标记和发动机喷口。模型为结构示意。", "rocket", False),
        ("rail_motion", "高铁结构行驶", "RailVehicle", "005-railvehicle", "观察转向架与轮轴沿轨道的运动。", "rail", False),
        ("robot_pick_place", "机械臂抓取演示", "RobotCell", "005-robotcell", "观察底座、肩肘和夹爪联动，依次比较接近、夹合和回撤。", "robot", False),
        ("conveyor_motion", "输送辊道与工件", "RobotCell", "005-robotcell", "观察辊轮转动及工件位移，辨认传感区域。", "conveyor", True),
        ("wind_turbine", "风机转子运动", "RenewableEnergy", "005-renewableenergy", "观察叶片绕转轴旋转，区分转子和固定塔架。", "wind", True),
        ("solar_tracker", "光伏组件角度调整", "RenewableEnergy", "005-renewableenergy", "观察光伏组件的倾角变化，核对支架与转轴关系。", "tracker", False),
        ("research_explode", "实验器材拆解", "ResearchBench", "005-researchbench", "比较工作台上器皿、键盘及显示器组件的连接关系。", "lab", False),
    ],
    "006": [
        ("porcelain_rotate", "瓷器旋转观察", "PorcelainVessels", "006-porcelainvessels", "观察瓶口、束颈、腹部纹饰和底足。", "porcelain", True),
        ("mortise_tenon_explode", "榫卯结构拆解", "JoineryWorkshop", "006-joineryworkshop", "分开榫舌、肩部和卯槽侧壁，辨认接触面。", "tenon_out", False),
        ("mortise_tenon_assembly", "榫卯结构组装", "JoineryWorkshop", "006-joineryworkshop", "让榫端沿插入方向回到卯口，核对装配顺序。", "tenon_in", False),
        ("dougong_layers", "斗拱结构分层", "JoineryWorkshop", "006-joineryworkshop", "逐层观察承托块和垂直交错臂。", "dougong", False),
        ("scroll_unroll", "传统卷轴展开", "LiteratiStudio", "006-literatistudio", "观察卷轴芯与展开幅面的位置变化。", "scroll006", False),
        ("timber_window", "传统格窗开合", "TimberGateway", "006-timbergateway", "找到木格窗的边框、格栅与转轴。", "window", False),
        ("pottery_process", "陶瓷成形观察", "PorcelainVessels", "006-porcelainvessels", "用高度和轮廓变化讨论成形。模型演示不等同真实烧制。", "pottery", False),
    ],
    "007": [
        ("law_book_turn", "法律文献翻页", "Documents", "007-documents", "查找规则使⽤的条款位置，核对引用版本。", "book", False),
        ("case_evidence", "法治案例证据展示", "Courtroom", "007-courtroom", "按事实、争点、证据和规则四步组织模拟案例。", "case", False),
        ("mock_court_roles", "模拟法庭角色入席", "Courtroom", "007-courtroom", "观察发言示意位置，并区分审判席、当事人席和书记员席。", "court_roles", False),
        ("mock_court_procedure", "模拟法庭教学流程", "ClerkBench", "007-clerkbench", "按法庭调查、质证、辩论和复盘顺序活动。", "clerk", False),
        ("justice_scales", "案例观点比较", "JusticeScales", "007-justicescales", "天平是讨论符号。判断仍应依据核实的证据和规则。", "scales", False),
    ],
    "008": [
        ("classroom_idle", "数字人待机", "DigitalStation", "008-digitalstation", "观察站姿和基本待机动作。", "avatar_idle", True),
        ("classroom_walk", "数字人行走", "DigitalStation", "008-digitalstation", "观察摆臂和摆腿时序。", "avatar_walk", True),
        ("classroom_sit", "数字人坐下", "DigitalStation", "008-digitalstation", "观察屈膝、髋关节收合和躯干姿态。", "avatar_sit", False),
        ("classroom_stand", "数字人站立", "DigitalStation", "008-digitalstation", "观察站起过程中的姿态转换。", "avatar_stand", False),
        ("classroom_raise", "数字人举手", "DigitalStation", "008-digitalstation", "练习课堂发言前举手示意。", "avatar_raise", False),
        ("classroom_talk", "数字人讲解动作", "DigitalStation", "008-digitalstation", "根据讲解手势整理课堂要点。", "avatar_talk", True),
        ("classroom_display", "智慧课堂教学大屏", "TeachingPodium", "008-teachingpodium", "依次显示观察、讨论、归纳三个课堂环节。", "classscreen", False),
    ],
    "009": [
        ("farm_tractor_motion", "农机行驶与轮组", "Tractor", "009-tractor", "观察车轮、车轴和行驶方向，讨论生产通行空间。", "tractor", False),
        ("irrigation_flow", "农田灌溉", "CropField", "009-cropfield", "沿滴灌主管、支管和出水位置观察水路。", "water_irrigate", True),
        ("crop_growth", "作物生长阶段", "CropField", "009-cropfield", "观察苗期和冠层形成。时序为教学示意。", "crop", False),
        ("rural_river", "乡村水面", "RiverAndPlan", "009-riverandplan", "沿水面流向找出河道和桥梁关系。", "riffle", True),
        ("rural_tree_wind", "果树风动", "CropField", "009-cropfield", "辨认枝、冠和果实随风变化。", "trees", True),
        ("greenhouse_vent", "温室通风开合", "Greenhouse", "009-greenhouse", "观察围护转轴，讨论通风条件。", "vent", False),
        ("rural_solar", "乡村光伏转向", "Greenhouse", "009-greenhouse", "观察小型设施倾角及与温室的布置关系。", "farm_solar", False),
        ("rural_day_night", "乡村沙盘昼夜", "RiverAndPlan", "009-riverandplan", "对比夜间的道路和公共设施照明。", "village_night", False),
        ("rural_workflow", "乡村产业研习流程", "Produce", "009-produce", "按种植、分级和储运三步整理课堂观察。", "route", False),
    ],
    "010": [
        ("archaeology_layers", "考古探方地层", "Archaeology", "010-archaeology", "依次观察示意层位、界面和登记位置。展件无真实出土编号。", "archaeology", False),
        ("local_vessel_rotate", "陶器旋转观察", "Archaeology", "010-archaeology", "观察陶器口沿、腹部轮廓和纹样分区。", "porcelain", True),
        ("local_artifact_explode", "考古器物结构观察", "Archaeology", "010-archaeology", "分别观察陶、石和骨器示意件，复原后比较陈列位置。", "relic", False),
        ("huai_river_flow", "淮河水面运动", "HuaiNavigation", "010-huainavigation", "观察水纹和顺水方向。速度与比例为教学示意。", "river010", True),
        ("boat_route", "舟船路径移动", "HuaiNavigation", "010-huainavigation", "沿水面移动观察船体、桨和桥的位置关系。", "boat", False),
        ("local_city_history", "地方城市历史变化", "BengbuTransport", "010-bengbutransport", "依次辨认道路、桥梁和街区，联系公开资料讨论交通变化。", "local_city", False),
        ("local_gallery_guide", "地方文化导览", "HuaiHistoryWall", "010-huaihistorywall", "依次查地图、历史资料和考古观察表。", "local_map", False),
    ],
}

# These clips may be broadcast by the room host. Other clips stay independent.
SHARED = {"history_timeline", "spirit_network", "city_growth", "satellite_deploy",
          "robot_pick_place", "mortise_tenon_assembly", "case_evidence",
          "classroom_display", "rural_workflow", "archaeology_layers", "historic_map_route"}
