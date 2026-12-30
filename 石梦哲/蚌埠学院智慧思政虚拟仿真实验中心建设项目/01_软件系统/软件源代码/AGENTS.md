# SmartEdu Codex Development Rules

## 永久工程维护规范

1. 唯一正式研发工程为 `D:\PycharmProjects\SmartEdu`。
2. 新会话先核对 Git 根目录、工作树、分支及提交，再读取根目录的 [AGENTS.md](AGENTS.md)、[README.md](README.md) 和 [项目架构说明.md](项目架构说明.md)。
3. 开发以当前工程为基础，禁止另建完整研发工程。
4. 十套场景各自只维护一份正式模型，正式路径由 `delivery/3d/catalog.json` 的 `final` 字段确定。
5. 模型、材质、动画、交互及场馆修改在现行正式文件及对应建模源码中完成。
6. 禁止建立 V5、V6、candidate、final-02 等并行候选目录。
7. 已验证且未发生变化的正式模型无需重新生成。
8. 修改模型时同步更新受影响的 FBX、GLB、贴图、动画、交互、哈希、清单、运行引用与缓存。
9. 删除前验证代码、数据库、动态加载、Maya 外部引用和交付依赖。保护有效源码、共享资源、数据库及用户修改。
10. 临时截图、录屏、日志和大型资产备份存入 D 盘项目外。必要的正式证据索引归档在 `docs`。
11. 保持现有成熟架构，仅按实际维护需要重构。
12. 优先复用现有公共能力。
13. 各馆主入口门框上方显示完整中文馆名。
14. 普通三维交互说明与实际模型原位绑定。
15. 通过连续漫游检查共面冲突、闪烁、悬浮、穿插与阻挡。
16. Maya 原件支持本机独立打开、编辑和播放动画。
17. 用户可见的模型、场景和交付文件采用中文名，保留稳定内部 ID、骨骼、路径与接口。
18. 每轮完成后回归相关业务和资源依赖，更新实际发生变化的文档。
19. 用原始证据记录模型、功能、测试、外部服务和正式验收状态。
20. 正式工程、Git 和客户交付排除个人工资、权重及个人工作量统计。
21. 正式交付目录由研发工程生成，只用于交付。
22. 版本历史用 Git 管理，大型不可再生资产在工程外保留可验证备份。
23. 后续开发从当前研发分支上的唯一正式维护基线接续。
24. 未经明确授权，禁止破坏性重置 Git、删除正式数据库或外部恢复备份、合并 main 或创建客户正式签收标签。
25. 维护实训资源时，分别核对桌面浏览器、Windows 客户端、Android 和 VR 真机、权利文件、内容审校与采购签收证据。离线练习包只提供操作校验条件，答案留在服务端。
26. 本轮集中研发结束后，按负责人明确提出的具体问题维护正式原件。外部条件不足的事项集中登记在 `docs/external-blockers.md`。


Project: SmartEdu XR / 智慧思政教育教学中心平台 V1.0

The overall product scope now includes:

1. 融媒体门户
2. 教师教学管理
3. 学生自主学习
4. 班级管理
5. 课程与教学资源
6. 作业考试及题库
7. 成绩与实践教学
8. 教学统计
9. 多端独立客户端
10. AI 智能体及数字人
11. 零代码三维场馆创作
12. 多人虚拟教学空间

These are product goals, not proof of completed functionality. W01–W04 remain
historical accepted/fixed baselines. New delivery follows the P00–P15 plan in
`docs/product-v1/tasks-p00-p15.md` and the requirement matrix in
`docs/product-v1/requirements-matrix.md`.

Do not claim hardware, AI, XR, client, school integration or multi-user features
are delivered unless their actual implementation and verification exist.

## AI 调用与凭据永久规则

- 真实开发验证仅允许请求本机 Ollama 回环接口，且仅使用已下载的本地 Qwen。禁止云模型、自动在线回退、静默下载和擅自安装软件。
- 未获负责人明确授权，禁止读取、查找、使用或复用本机第三方 AI API 密钥、其他项目配置、系统环境变量中的第三方凭据、浏览器 Cookie、账号令牌以及开发工具订阅或登录授权。
- 禁止擅自申请、开通或购买服务，禁止消耗他人额度。禁止通过非官方接口调用模型。真实在线调用必须经过负责人明确授权，用户主动配置合法凭据、选择模型并确认当次请求。
- 在线服务默认关闭。在线测试只允许明确标识的模拟测试及权限、地址、错误处理和加密验证。上线授权、在线连接和本地模型推理分别据实记录。
- 个人配置及凭据隔离管理，密钥由工程及数据库之外的专用主密钥加密。界面、日志、报错与导出严禁回显完整密钥。课程资料、历史会话和场景上下文禁止自动发送到在线服务。官方账号授权与 API 推理权限分别核对。

- AI 交互课件沿用现有课程归属、班级授权和教师确认及管理员审核。正式发布前须核对逐页讲稿、题库快照和引用原件。
- 安装在服务端的本机语音引擎只能使用已具备许可的音色。分开记录合成、转写、数字人讲解动作及音素级口型的实际验证。

## Required working sequence

1. Read this file, `docs/requirements.md`, `docs/tasks.md`, `docs/progress.md`
   and the current task card before editing.
2. Inspect the working tree and existing code. Preserve unrelated user changes.
3. Confirm the task's requirement IDs, dependencies, acceptance criteria and
   explicit exclusions.
4. Make only the changes required by the current work package.
5. Generate migrations for every model change and run them locally.
6. Run Django checks, relevant automated tests and a browser/server smoke test.
7. Record actual commands and results. Never claim a command, interface or
   acceptance item passed when it was not executed.

## Collaboration with ChatGPT and project owner

- The project owner controls product direction, procurement interpretation,
  priorities and formal acceptance.
- ChatGPT may provide architecture, UI/UX, Maya scripts, code and technical
  proposals as research input. Its output is not accepted until Codex reads the
  actual repository, adapts it, executes it, tests it and records evidence.
- Codex owns repository-specific integration, Maya execution, compilation,
  debugging, automated tests, browser/client verification and Git history.
- Every external input uses a stable `COLLAB-YYYYMMDD-NNN` identifier and is
  documented under `collaboration/incoming/`.
- At the end of each completed development stage, run
  `tools/export_chatgpt_collaboration.ps1`. The generated ZIP must use
  `SmartEdu-XR-COLLAB-<short-commit>.zip`, be written under
  `collaboration/outgoing/`, use real working-tree model files rather than LFS
  pointers, exclude secrets/databases/dependencies/caches, and include
  `COLLAB-MANIFEST.json`, validation evidence and `NEXT-CHATGPT-TASK.md`.
- Review external code for compatibility, dependencies, licenses, unsafe file
  access, secrets, injection risk, authorization bypass and data migration
  impact before integration. Record the decision under `collaboration/reviews/`.
- Never overwrite formal project code mechanically. Adapt imports, interfaces,
  models, tests and migrations to the actual repository while preserving
  unrelated user work and existing functionality.
- Record the final commit and actual verification under
  `collaboration/integrated/`; record runtime results, failures and screenshot
  indexes under `collaboration/feedback/`.
- When requesting ChatGPT assistance, provide only the current commit, relevant
  directory structure, actual interfaces/source excerpts, versions, sanitized
  errors, expected behavior and evidence. Never send passwords, hashes, tokens,
  production databases, customer data, student private data or internal school
  credentials.
- For Maya collaboration, share the current script, real object hierarchy,
  model/material statistics, camera/light parameters, export settings, renders
  and engine-load result. Unsupported claims remain marked unverified.
- Every formal P12 scene must produce at least four real screenshots: entrance,
  interior wide view, key exhibit area and top-down structure. A technical
  prototype or unexecuted ChatGPT script must never be counted as a completed
  formal scene.
- The P00-P15 plan, existing database, branches and implemented features remain
  authoritative. Establishing the collaboration workflow does not authorize an
  automatic jump to the next work package.

## Engineering constraints

- Use the project `.venv` with Python 3.12. Do not replace or alter the system
  Python 3.10.6, Maya Python, system PATH or global Windows settings.
- Keep the application a modular Django monolith using server-rendered Django
  Templates. Do not introduce a separate SPA or microservices for the initial
  scope.
- Keep local development on SQLite and avoid database-specific code that would
  block a later PostgreSQL deployment.
- Enforce roles and object access in server-side views/services. Hiding a UI
  control is not an authorization control.
- Treat `User.role` as the authoritative business role. `is_superuser` is an
  independent technical-maintenance identity and must never be inferred from a
  business role, form field or Django Group.
- Synchronize managed Django Groups from the role service. Groups carry model
  capabilities only; they must not become a competing business-role source.
- Business account forms must never expose or accept `is_superuser`, `is_staff`
  or direct permission assignment for ordinary administrators.
- Never commit `.env`, passwords, secrets, real school credentials, private
  student data, local databases or uploaded user files.
- Only display published content to public users. Content workflow states must
  be enforced on the server.
- Validate uploaded file type, size and access rights. Never serve executable
  files as learning resources.
- Prefer accessible semantic HTML, visible focus states and responsive layouts.
  Follow the Deep Blue editorial design tokens in `docs/ui-design.md`.
- Do not add decorative buttons, fake counts or links that cannot perform the
  represented business action.
- All user-visible copy is Simplified Chinese except the SmartEdu brand. Avoid
  exposing framework names, task IDs, API terms or database terms in user UI.
- Use Chinese date formatting (`Y年n月j日`, `H:i`) in user-facing surfaces.
- Use icons only for navigation, status and action recognition. Do not use emoji
  as interface icons.
- Give each business role a task-appropriate layout: learner, editorial, and
  enterprise-management surfaces must not be identical reskins.
- Reference-image learning must follow `docs/reference-ui-analysis.md`. Never
  copy third-party logos, screenshots, imagery, metrics or protected layout
  assets.
- Business features not yet implemented must use explicit Chinese empty states
  or “建设中/待开放” status. Never simulate courses, content, review records,
  files, charts or statistics.
- Before merging a user-facing work package, verify desktop/tablet/mobile
  layouts, real asset loading, Chinese localization and all existing tests.
- Treat the accepted W03 Deep Blue Chinese commercial design as the frozen
  baseline. Do not perform broad homepage or role-workspace redesigns during
  W04–W12 unless a real business requirement requires a scoped change.
- W04–W12 must deliver business functionality, Chinese interface states and
  relevant interactions together. Visual placeholders cannot substitute for a
  working business operation.
- Broad artistic, typography, density, motion and cross-module visual refinement
  belongs to W13 and is tracked in
  `docs/w13-commercial-refinement-backlog.md`.
- Category hierarchy maximum is three levels. Keep cycle, sibling-name, slug,
  visibility and deletion checks in backend services even if the UI also
  validates them.
- Public category navigation must query visible database records. Never restore
  hard-coded configurable category links in templates.
- Hiding a parent must hide the complete descendant branch from navigation and
  direct public URLs.
- Parent moves must evaluate the moved category's full subtree height, not only
  the target parent depth.
- Enforce sibling-name uniqueness in the database and surface integrity races as
  normal validation feedback.
- Privileged account transitions must re-fetch and lock affected rows inside a
  transaction before deactivating or demoting an administrator.
- Delivery packages P03–P15 may contain multiple related models, migrations,
  services, templates and tests as one coherent business closure. Stop at the
  requested P-stage boundary.
- Teacher-owned and class-authorized data must enforce object permissions in the
  server. Hiding navigation is not authorization.
- Uploaded teaching resources must be served through permission-checked views,
  never exposed as public static files.
- Demo courses, classes or resources must be visibly identified as demonstration
  data and must never be inserted into the formal database automatically.
- Assessment items must snapshot question text, answer, explanation, score and
  version; editing a bank question must not mutate historical assessments.
- Exam deadlines, durations and attempt counts must be checked on the server.
  Browser countdowns are informational only. Submit and grade publication must
  be idempotent and transaction-safe.
- Correct answers and explanations must not be exposed during an active exam or
  before the teacher explicitly publishes the grade.
- Learning duration must come from explicit server-validated sessions and
  heartbeats. Reject or cap abnormal intervals; never count open-page time as
  effective learning.
- Practice attachments and article covers must use permission-checked streaming;
  private storage must not generate public URLs.
- All article rich text must be sanitized server-side with a tag/attribute/link
  allowlist. Editors cannot publish around administrator review.
- News, notices and public article details must require published state and a
  fully visible category ancestor chain.
- Charts and analytics must use real database records and show honest empty
  states when no data exists.
- Client APIs must remain versioned and use the standard JSON envelope. Persist
  only hashed access/refresh tokens on the server; protected file bytes require
  an object permission check and a valid short-lived download grant.
- The Windows client is a native WPF application. Do not substitute a WebView,
  browser shortcut or static webpage for the desktop client. Store tokens only
  through Windows DPAPI and keep DPAPI ciphertext unchanged on every state save.
- Offline authorization must be time-limited and must not bypass later course,
  class, account or resource revocation when connectivity returns.
- Formal 3D teaching scenes, virtual halls, buildings, exhibits, digital-human
  assets and their animations must be produced in the installed Autodesk Maya
  2025. Keep editable `.ma`/`.mb` source scenes and link source, export,
  textures, renders and license metadata in a manifest.
- Maya Python is separate from the Django `.venv`. Use
  `E:\Maya2025\bin\mayapy.exe` or `mayabatch.exe`; do not modify global PATH.
- Never claim an FBX, glTF, GLB, Arnold render, Unity build, VR build or device
  test passed unless the command/export/build was actually executed and its
  output validated. Do not use CSS, SVG, 2D images or block placeholder models
  as evidence of formal Maya venue production.
- Preserve object hierarchy, names, origins and transforms in runtime exports.
  Use `HOTSPOT_` and `COL_` prefixes for interaction and collision metadata.
- Formal P12 scene work requires ten materially distinct, licensed teaching
  scenes with performance profiles; color/title swaps of one room do not count.
- Formal Chinese delivery copies must keep a stable internal asset ID and runtime
  path separate from the Chinese display/file name. Do not rename runtime FBX,
  GLB, database references, client caches, skeletons or animation clips unless
  every consumer, manifest and test is updated and reverified.
- `delivery/中文资产交付/` is a copy-only package. Its Chinese-named FBX/GLB,
  Maya copies and effect images must be reimported and hash-checked; original
  reports remain traceable under their original names.
- Tender originals, user manuals, installation instructions and acceptance
  materials belong under `docs/`. If an original tender file is unavailable,
  only the extracted-text copy may be retained with an explicit provenance
  warning; never fabricate an original document.
- P12 continues from the ten current Maya masters. Technical validation and owner art acceptance are independent states.
- Independent software work may continue in parallel, but Maya source files,
  split FBX exports, GLB validation, four real view screenshots and delivery
  manifests are mandatory before a P12 scene can be shown as ready.
- Do not replace the SQLite development database with PostgreSQL, Redis or a
  cloud service without separate authorization and backup/restore validation.

- Android 调试签名、浏览器视口模拟、模拟器及真机测试分别记录。多端课件、场景和文件继续执行服务端授权。

- 独立实训必须具备授权入口、操作片段、观察任务、服务端评价和学习记录。数字资源数量、设备验收及采购签收各按证据记录。

## Git and evidence

- Work task-by-task and commit a coherent, tested slice.
- Commit messages start with the work package, for example
  `W01: initialize Django project foundation`.
- Record migration files in Git. Never commit `db.sqlite3` or `.venv`.
- A task meets its Definition of Done only after real checks and tests pass.
- Use revertible Git history. Do not use destructive reset/checkout commands on
  user work without explicit approval.

## External systems

No real school authentication or practical-training API has been approved or
provided. Until interfaces and test accounts exist, integrations must use a
clearly named mock adapter and remain marked as not production-connected.
