# 智慧思政教育教学中心平台 V1.0

内部代号：**SmartEdu XR**

研发维护入口见 [项目架构说明](项目架构说明.md) 与 [全面审计及整理报告](docs/项目全面审计及整理报告.md)。

当前成果交付与展示按七类归档，本机导航位于 `E:\Codex\SmartEdu-XR-Gitee交付\SmartEdu-XR\README.md`。正式研发仍从本目录启动。

项目目录：`D:\PycharmProjects\SmartEdu`

**研发单位：秉奇数字公司。** SmartEdu XR 将高校思政课程、班级教学、在线考核、AI 助教和三维仿真实训集中在同一平台。

## 展示截图

以下截图来自项目已有的本地演示验证，使用演示账号和教学示例。

![教师工作台](docs/evidence/ProductCompletion/showcase-teacher-1440.png)

![数字人技术样例](docs/evidence/ProductCompletion/showcase-digital-human-student.png)

![党史教育展馆网页漫游](docs/evidence/PartyHistory001/网页-第一人称.png)

## 工程结构与使用权限

- `apps/`、`templates/`、`static/` 包含 Django 业务模块、服务端模板和 Three.js 页面。
- `config/` 与 `integrations/` 管理应用入口、Uvicorn/ASGI、模型和语音适配。
- `client/` 包含 .NET 8 WPF Windows 客户端和 Android 客户端。
- `assets3d/`、`delivery/3d/` 包含 Maya 原件维护工具、场馆清单和 FBX/GLB 资产。生产模板及验证记录分别位于 `deploy/` 和 `docs/`。
- 源码、模型、教学资源与交付包须按权利人授权使用。对外展示前应核实第三方图片、贴图、字体等许可，取得负责人发布确认。


## 产品简介

智慧思政教育教学中心平台 V1.0 是面向高校思政课程、实践教学和数字资源的
一体化教学平台。系统以蚌埠学院智慧思政虚拟仿真实验中心建设项目的采购需求
作为自主研发对标，包含融媒体门户、课程资源、班级、作业考试、学习记录、
教学统计、AI 教学助手、三维场景和 Windows 客户端能力。

本项目不冒充学校官方系统，不声称已经取得学校委托、正式投标资格、采购中标或
正式验收。十套三维场景当前是按实际 Maya 流程生产的技术与生产候选资产，正式
艺术质量、史料内容、字体/贴图/模型授权和负责人签收仍需完成。

## 当前实际功能

- 管理员、教师、学生、内容编辑四类服务端业务角色及对象权限隔离。
- 数据库驱动多级栏目、动态门户导航和新闻公告审核发布。
- 教师班级、学生成员、课程、章节、课件和受保护资源访问。
- 五种题型题库、作业、考试、答题卡、服务端计时、自动评分和人工批阅。
- 学习进度、服务端学习时长、课程问答、实践任务和成绩发布。
- 管理员、教师、学生真实数据工作台和中文图表。
- 版本化 `/api/v1/` 接口、哈希令牌、Range 下载和离线学习同步。
- 原生 .NET 8 WPF Windows 客户端、DPAPI 令牌保护、下载管理和离线内容。
- Three.js 真实 GLB 加载、第一人称漫游、碰撞、热点、零代码编辑、版本恢复。
- 鉴权 WebSocket 教学房间、成员位置朝向、课堂聊天、敏感词拒绝和轮询回退。
- 十类内置教学智能体、自定义智能体、课程知识关联、模型切换和审核草稿。
- 原创 Maya 技术数字人、骨骼、蒙皮、待机/行走/讲解/口型动画及受保护预览。

## 快速启动

### 直接查看演示成果

双击项目根目录的 [一键启动教学平台](一键启动教学平台.bat)，即可启动本机隔离演示环境并打开
<http://127.0.0.1:8793/accounts/login/>。登录页列出五个测试账号和统一演示密码，点击账号即可填入表单。
演示服务已经运行时，再次双击会打开当前版本的登录页。

### 异地阶段成果检查

使用 [在线检查控制台](deploy/在线检查控制台.bat) 启动、查询链接或停止。运行中的 HTTPS 入口在 `E:\Codex\SmartEdu-XR-在线检查\运行状态.json`。该实例使用 8794 回环端口、单独的演示数据库和完整本机教学资产。专用账号由负责人私下发送。主机休眠、断网或隧道重连会影响临时地址。详见 [在线检查运行说明](deploy/在线检查运行说明.md)。

安装环境、三维及交付入口见 [项目架构说明](项目架构说明.md)。登录后可在教师工作台的「三维教学场景」或学生工作台的「虚拟仿真实训」打开授权场景。

### 启动正式开发环境

技术维护人员可在项目根目录执行以下命令。

```powershell
Set-Location "D:\PycharmProjects\SmartEdu"
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py init_role_groups
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

浏览器访问 <http://127.0.0.1:8000/>。

需要实际验证 ASGI WebSocket 时执行：

```powershell
.\.venv\Scripts\python.exe -m uvicorn config.asgi:application `
  --host 127.0.0.1 --port 8000 --ws websockets
```

本项目不会在源码中预置明文管理员密码，也不会在启动时重置已有账号。管理员使用
现有账号登录；新账号由授权管理员创建。

## 主要入口

| 入口 | 地址 |
| --- | --- |
| 公开门户 | `/` |
| 统一登录 | `/accounts/login/` |
| 教师中心 | `/teaching/` |
| 学生学习中心 | `/learning/` |
| 内容编辑 | `/editor/` |
| 平台管理 | `/manage/` |
| 三维场景 | `/teaching/xr/`、`/learning/xr/` |
| AI 教学助手 | `/ai/` |
| 数字人预览 | `/ai/digital-human/` |
| 客户端 API | `/api/v1/` |
| Django 技术后台 | `/admin/` |

## 用户手册与交付文档

- [正式 Word 用户手册](docs/用户手册/蚌埠学院智慧思政虚拟仿真实验中心建设项目用户手册.docx)
- [正式 PDF 用户手册](docs/用户手册/蚌埠学院智慧思政虚拟仿真实验中心建设项目用户手册.pdf)
- [当前用户手册](docs/用户手册/用户手册.md)
- [采购需求追踪矩阵](docs/product-v1/requirements-matrix.md)
- [P00–P15 任务计划](docs/product-v1/tasks-p00-p15.md)
- [安装与生产部署说明](deploy/README.md)
- [外部环境与授权阻塞](docs/external-blockers.md)
- [多端安装授权清单](docs/multi-end-environment-checklist.md)
- [数字人与语音边界](docs/digital-human.md)
- [中文模型交付目录](delivery/中文资产交付/README.md)
- [十套场景目录清单](delivery/3d/catalog.json)

## 中文三维资产

双击 [打开全部三维模型](打开全部三维模型.bat)，即可在 Maya 2025 中文选择十套正式场景和原创数字人。查看中心支持相机、贴图检查、部件定位、动画时间轴及播放控制。
切换时会提示处理未保存修改。Maya 查看中心的本机环境保存在项目外的 D 盘目录。

正式原件位于 `delivery/3d/final/SE-SCENE-001…010/model-source/`。十馆的 Maya 原件、运行模型、
动画与中文 FBX 入口见 [正式资产索引](docs/维护基线/十馆正式资产索引.json)。
已有 V3 来源继续承担兼容导入和导出依赖。客户交付见 `delivery/正式交付/SmartEdu-XR-V1.0`。

## AI 教学助手

现有 AI 工作台以本机 Ollama Qwen 为默认推理服务。在线个人配置与额度授权见 [AI 教学助手使用说明](docs/AI教学助手使用说明.md)。

## AI 交互课程

教师在本人草稿课程中打开 **AI 交互课件**，可上传 PDF、PPTX 或 DOCX，解析原件并用本机 qwen3:4b 逐页生成讲稿。编辑讲稿、课件页顺序、时长、题库节点、字幕和数字人后确认，沿用课程管理员审核发布。学生获授权后可播放、作答、续学及使用带原文页引用的问答。教师可导出 Word、Excel、工程 ZIP、学习 CSV 和 720p／1080p 的带字幕 MP4。

Windows 已安装普通话音色时，可按页生成 WAV。语音播放可触发原创数字人讲解动作。WAV 转写结果须人工核对。旧版 PPT 可先转为 PPTX 或 PDF。浏览器示范课及采购限制见 [当前研发与验收记录](docs/product-v1/交互课程验收及采购状态.md)。

Android 和平板使用同一个调试 APK。原生账号和目录复用现有 API，课件、场馆和房间在应用内打开。详见 [多端验收](docs/多端与多人交付验收.md)。

三维学习场景提供独立实训目录，可按场馆、类别和关键字筛选。十馆累计 200 项内部实训通过桌面浏览器验证。学生在线保存授权场馆后，可在同一个浏览器离线作答。保持离线场馆页面打开，或联网后重新打开对应场馆，系统会用原学生账号同步并在服务端判分。复制记录并在「同步离线实训」粘贴是备用入口。详见 [专项验收](docs/专项交付验收.md)。

正式维护基线使用本工程及原交付目录。集中研发已经结束。之后按负责人提出的具体问题维护，外部联调状态见 [外部事项](docs/external-blockers.md)。

最新版客户端支持为有权访问的场馆下载离线包。十馆已在禁用网络的 Edge 中逐套验证本地模型加载和动画播放。Windows 与 Android 客户端断网操作仍待装机核验。008 多人课堂已验证第三人称视角、行走和待机同步，以及教师发言管理。

## Windows 客户端

实际自包含发布包：

```text
delivery\windows-client\SmartEdu-XR-Windows-1.0.0-win-x64.zip
```

解压后运行 `SmartEdu.Desktop.exe`。客户端默认连接
`http://127.0.0.1:8000/api/v1/`，可在客户端内修改服务端地址。访问令牌使用
Windows DPAPI 保护。客户端源码位于 `client/SmartEdu.Desktop/`。

## 部署

开发环境使用 SQLite。正式部署模板位于 `deploy/`，包含 PostgreSQL、Redis、
Uvicorn/ASGI、Nginx、Dockerfile 和环境变量示例。当前机器未实际安装 PostgreSQL、
Redis 或完成 HTTPS/Docker 生产部署，因此不能把这些模板称为生产验收结果。

生产环境必须：

1. 在独立测试库完成迁移、账号保全、备份恢复和并发测试。
2. 配置 HTTPS、反向代理和正式媒体/备份存储。
3. 为 WebSocket 多 worker 配置共享通道层或粘性房间路由。
4. 完成容量、安全、日志、监控和回滚验证。

## 测试与验证

### 001 党史教育展馆

当前可编辑原件为 `delivery/3d/final/SE-SCENE-001/model-source/SE-SCENE-001-Final.ma`。双击项目根目录的
`打开全部三维模型.bat` 后选择「党史教育展馆」。独立讲解员原件与动画 GLB 位于同一正式场景目录。
本地隔离演示使用 `.venv\Scripts\python.exe tools/start_showcase.py --review`，登录后打开
`/learning/xr/demo-party-history-hall/`。页面内可使用地图、展品、讲解、任务与画质控制。

[001 的技术验收和 50 项交互状态](docs/acceptance/P12-001-正式场馆整理.md)记载工程面积、教学示意展品、
实际采样结果和待确认事项。现行复核以全面审计及整理报告为准。

### 002、003、004 三馆

革命历史纪念馆、中国精神谱系馆和改革开放成就馆均由 Maya 2025 在现行原件上扩建，
开放新专题视点、讲解员空间卡片及展项教学活动。路径及当前实测范围见
[三馆技术验收](docs/acceptance/P12-002-004-三馆技术验收.md)。

### 005、006、007 三馆

科技创新实践馆、中华文化传承馆及法治教育展馆在现行正式原件上深化。三个焦点实践为齿轮传动、
传统织机及证据材料，007 同时支持多人席位和教师同步教学材料。详见 [三馆技术验收](docs/acceptance/P12-005-007-三馆技术验收.md)。

### 008 沉浸式思政课堂

正式场景包含约 1,120 平方米、十个教学区域及五排 40 座。隔离演示入口为
`/learning/xr/demo-se-scene-008/`，提供多人占座、房间协作白板、主持教师控制课件以及九馆入口。
Maya 原件、独立中文 FBX、浏览器实测及建设缺口参见 [008 建设与验收](docs/acceptance/P12-008-沉浸式思政课堂.md)。

### 009 乡村振兴实践馆

可编辑原件位于 `delivery/3d/final/SE-SCENE-009/model-source/SE-SCENE-009-Final.ma`。
在一键查看中心选择「乡村振兴实践馆」。隔离演示路径为 `/learning/xr/demo-se-scene-009/`。
从室内成果馆向北进入室外村庄，使用地图导航，或打开「任务」中的十项训练。
场景及温室、水质、功率和经营读数均为教学示意。[009 建设与验收](docs/acceptance/P12-009-乡村振兴实践馆.md)。

### 010 地方历史文化馆

可编辑原件为 `delivery/3d/final/SE-SCENE-010/model-source/SE-SCENE-010-Final.ma`。
在一键查看中心选择「地方历史文化馆」，网页入口为 `/learning/xr/demo-se-scene-010/`。
点击场馆空间图标可打开展品卡或与动画同步的控制。地图可在观察点和自动步行间切换。
「任务」提供八项本地实践。原始素材的出处、示意资产范围和当前验收见
[010 建设与验收](docs/acceptance/P12-010-地方历史文化馆.md)。

现行技术回归、运行性能与采购证据见 [全面审计及整理报告](docs/项目全面审计及整理报告.md)。
十馆持续展示可用场馆顶部的「暂停全部动画」统一控制，也可在展品卡片内单独控制。参见 [十馆动态展示与建模维护](docs/acceptance/P12-十馆动态展示与建模维护.md)。
历史冻结证据见 [此前交付审阅](docs/acceptance/P12-最终交付审阅.md)。

## 当前未完成与外部阻塞

- Android 手机、平板和 VR 独立客户端缺少 SDK、运行环境和真实设备。
- Unity/OpenXR 工程尚未建立和验证。
- 本机 Ollama 文本推理已通过实测。在线模型实接、TTS/ASR、语音克隆及正式数字人授权待验证。
- 十套场景尚未获得负责人正式艺术签收、正式史料和授权素材。
- PostgreSQL、Redis、多 worker WebSocket、HTTPS 和生产容量尚未实际部署验证。
- 软件著作权证书和学校正式验收材料需项目负责人办理。

历史记录可通过 Git、现用兼容依赖及工程外恢复目录追溯。
