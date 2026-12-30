import { localGuide, localQuestions, mountLocalPractice } from "./local-history-practice.js?v=2";
import { ruralGuide, ruralQuestions, mountRuralPractice } from "./rural-practice.js?v=2";

const QUESTIONS = [
  { prompt: "线装书用什么结构固定书芯？", answers: ["穿线与书衣", "金属齿轮", "压印滚筒"], correct: 0,
    explanation: "装订线穿过书芯预留孔，书衣保护内页。" },
  { prompt: "手摇印刷设备的纸张通常先经过哪里？", answers: ["出水弯管", "进纸台", "通信接线端"], correct: 1,
    explanation: "进纸台对齐纸张，再由滚筒带动并压印。" },
  { prompt: "河谷沙盘的分层结构帮助观察什么？", answers: ["档案袋编号", "人物肖像", "地形高度与河谷落差"], correct: 2,
    explanation: "相邻台阶代表高程差，可结合河道观察地形。" },
];

function element(tag, text, options = {}) {
  const node = document.createElement(tag);
  node.textContent = text;
  Object.assign(node, options);
  return node;
}

export function mountPartyHistory(root, data, hooks) {
  const overlay = root.querySelector("[data-party-history]");
  const panel = overlay.querySelector("[data-ph-content]");
  const heading = overlay.querySelector("[data-ph-heading]");
  const body = overlay.querySelector("[data-ph-body]");
  const currentLabel = overlay.querySelector("[data-ph-current]");
  const status = overlay.querySelector("[data-ph-announcement]");
  const rural = data.scene === "009";
  const classroom = data.scene === "008";
  const wing = ["002","003","004","005","006","007"].includes(data.scene);
  const local = classroom || rural || wing || data.scene === "010";
  const questions = rural ? ruralQuestions : local ? localQuestions : QUESTIONS;
  const storageKey = "smartedu.party-history." + (local ? data.scene+"." : "") + hooks.profile;
  const lookup = new Map(data.galleries.map(gallery => [gallery.id, gallery]));
  const empty = () => ({ visited: [], saved: [], answers: {}, completed: {} });
  let progress = empty();
  try {
    const stored = JSON.parse(localStorage.getItem(storageKey));
    if (stored?.visited && stored?.saved && stored?.answers) progress = stored;
  } catch {
    // The scene remains usable when browser storage is unavailable.
  }
  progress.completed ||= {};
  if(local) overlay.classList.add("local-history");
  let chapter = "entry";
  let panelName = "";
  let visitedEntrance = false;
  let announcementTimeout;
  let disposePreview;
  let automatic=false;
  let disposePractice;

  function clearPreview() {
    disposePreview?.();
    disposePreview = null;
  }

  const action = (label, callback) => {
    const button = element("button", label, { type: "button" });
    button.addEventListener("click", callback);
    return button;
  };
  const save = () => {
    try {
      localStorage.setItem(storageKey, JSON.stringify(progress));
    } catch {
      // Progress remains available for the current page.
    }
  };
  function announce(message) {
    status.textContent = message;
    clearTimeout(announcementTimeout);
    announcementTimeout = setTimeout(() => { status.textContent = ""; }, 4300);
  }
  function arrive(id, walkedIntoEntrance = false) {
    if (walkedIntoEntrance && !visitedEntrance) {
      visitedEntrance = true;
      announce(`欢迎参观${data.title || "党史教育展馆"}。可使用地图选择展区。`);
    }
    if (!progress.visited.includes(id)) {
      progress.visited.push(id);
      save();
      if (id !== "entry") announce("已到达" + lookup.get(id).label);
    }
    chapter = id;
    currentLabel.textContent = lookup.get(id).label;
  }
  function close() {
    if(panelName==="practice")hooks.motion?.endTask();
    disposePractice?.();
    disposePractice=null;
    clearPreview();
    panel.hidden = true;
    panelName = "";
  }
  function navigate(id) {
    const gallery = lookup.get(id);
    if(local && automatic) {
      if(!hooks.navigate(gallery.arrival,()=>arrive(id))){
        announce("当前位置暂时无法连通该展区，先移动到主通道。");
        return;
      }
      close();
      announce("正在沿通道前往"+gallery.label+"，按 Esc 可停止。");
      return;
    }
    if (!hooks.focus(gallery.position, gallery.target)) {
      announce("该视点暂时被场景对象占用。");
      return;
    }
    close();
    arrive(id);
    if (id !== "entry") announce("已到达" + gallery.label);
  }
  function map() {
    const guide = element("div", "", {className:"party-history-map"});
    for (const gallery of data.galleries) {
      const item = action(gallery.label, () => navigate(gallery.id));
      if(!local) item.style.gridArea = gallery.id;
      if (chapter === gallery.id) item.setAttribute("aria-current", "location");
      guide.append(item);
    }
    const route = local ? data.galleries.map(gallery=>gallery.id) :
      ["entry", "theme", "founding", "revolution", "construction", "new-era", "theatre", "study", "interactive"];
    const next = () => route.find(id => !progress.visited.includes(id)) || route[(route.indexOf(chapter) + 1) % route.length];
    body.append(element("p", local ? "选择展区进入对应视点，或启用自动步行查看沿途展陈。" :
      "上方为北面。选择展区可切换到参观视点。"),
      action("前往推荐展区", () => navigate(next())), guide);
    if(local){
      const mode=action(automatic?"切换到自由视点":"启用自动步行导览",()=>{
        automatic=!automatic;
        if(!automatic)hooks.stopNavigation();
        open("map");
      });
      mode.setAttribute("aria-pressed",String(automatic));
      body.prepend(mode);
    }
  }
  function showExhibit(exhibit) {
    clearPreview();
    const saved = progress.saved.includes(exhibit.id);
    const preview = element("div", "", {className:"party-history-preview"});
    body.replaceChildren(
      element("h3", exhibit.title),
      element("p", exhibit.description),
      element("p", exhibit.source),
      action("独立观察展品", () => {
        clearPreview();
        preview.replaceChildren();
        disposePreview = hooks.inspectExhibit(exhibit.node, preview);
        if (!disposePreview) announce("该展品暂时无法单独显示。");
      }),
      action("在场景中观察", () => {
        if (hooks.focus(exhibit.view, exhibit.position)) {
          close();
          hooks.exhibit?.(exhibit.id);
        } else announce("该展品视点暂时不可达。");
      }),
      action(saved ? "取消收藏" : "收藏展品", () => {
        progress.saved = saved ? progress.saved.filter(id => id !== exhibit.id) : [...progress.saved, exhibit.id];
        save();
        showExhibit(exhibit);
      }),
      action("返回展品目录", () => open("exhibits")),
      preview,
    );
  }
  function exhibits() {
    const choices = element("select", "", { ariaLabel: "筛选展区" });
    choices.append(new Option("全部展品", "all"));
    for (const gallery of data.galleries) choices.append(new Option(gallery.label, gallery.id));
    choices.value = data.exhibits.some(item => item.zone === chapter) ? chapter : "all";
    const results = element("ul", "");
    const refresh = () => {
      const selected = data.exhibits.filter(item => choices.value === "all" || item.zone === choices.value);
      results.replaceChildren(...selected.map(item => {
        const line = element("li", "");
        line.append(action(item.title, () => showExhibit(item)));
        return line;
      }));
    };
    choices.addEventListener("change", refresh);
    refresh();
    body.append(choices, results);
  }
  function guide() {
    if (wing) {
      const guide = data.exhibits.find(item=>item.id==="guide");
      if (guide) body.append(
        element("p",guide.description),
        action("播放欢迎动作",()=>hooks.play(guide.motion)),
        action("播放讲解手势",()=>hooks.play(guide.motion.replace("_welcome","_speak"))),
        action("暂停或继续",()=>hooks.toggle()),
      );
      body.append(action("打开场馆地图",()=>open("map")),
        action("查看教学活动",()=>open("study")));
      return;
    }
    const topics = classroom ? [
      ["课堂导入","classroom_talk","先提出可讨论的问题，再用资料核对依据。"],
      ["观察课堂手势","classroom_raise","举手动作可在动态教学演示中观察并复原。"],
    ] : rural ? ruralGuide : local ? localGuide : [
      ["欢迎", "guide_welcome", "欢迎参观。建议先到中央主题展厅观察书卷，再进入四个历史展区。"],
      ["指引", "guide_point", "地图中的推荐展区会根据已到达的地点更新。"],
      ["讲解", "guide_speak", "在展品目录中找到线装书。留意穿线孔、书衣与书芯的位置。"],
      ["结束", "guide_finish", "可打开参观任务检查所到展区、收藏和答题情况。"],
    ];
    const notes = element("p", topics[0][2], {role:"status"});
    for (const [label,clip,text] of topics) body.append(action(label, () => {
      notes.textContent = text;
      hooks.play(clip);
    }));
    body.append(notes, action("暂停或继续", () => hooks.toggle()),
      action("打开导览地图", () => open("map")));
  }
  function study() {
    if (wing) {
      body.append(element("p", "完成展项结构观察，将步骤按工作顺序排列。"));
      const task = {
        "002": ["电报键工作顺序", "signals", ["按下按钮","杠杆绕支点运动","触点闭合"]],
        "003": ["卫星帆板展开观察", "science", ["观察帆板初始位置","查看铰链转动","观察展开终点"]],
        "004": ["集装箱装卸顺序", "trade", ["起升货箱","平移小车","下降落位"]],
        "005": ["齿轮传动观察", "precision", ["识别主动轮","观察从动轮方向","比较两轮角速度"]],
        "006": ["织机工作顺序", "weaving", ["观察经线位置","送出梭子","观察卷布轴转动"]],
        "007": ["证据材料观察", "evidence", ["查看材料来源","核对要说明的事实","记录仍需核对的事项"]],
      }[data.scene];
      const [title, id, labels] = task;
      const picked=[];
      const feedback=element("p",progress.completed[id] ? "已完成并保存在本机。" : "",{role:"status"});
      function choose(index,button) {
        if (index!==picked.length) {
          picked.length=0;
          options.forEach(item=>item.disabled=false);
          feedback.textContent="顺序不正确，请观察动作后重试。";
          return;
        }
        picked.push(index);
        button.disabled=true;
        if (clip && ["005","006","007"].includes(data.scene))
          hooks.previewStep(clip,[0,.40,.76][index]);
        if (picked.length===labels.length) {
          progress.completed[id]=true;
          save();
          feedback.textContent="顺序正确，已保存本机学习记录。";
        } else feedback.textContent=`已完成 ${picked.length} / ${labels.length} 步。`;
      }
      const clip = data.exhibits.find(item=>item.id===id)?.motion;
      const options=[1,2,0].map(index=>{
        const button=action(labels[index],()=>choose(index,button));
        return button;
      });
      if(data.scene==="007") body.append(action("打开模拟庭审",()=>hooks.classroomArea("live")));
      body.append(element("h3",title),action("定位并查看设备",()=>navigate(id)),...options,feedback,
        action("重置活动",()=>{
          delete progress.completed[id];
          save();
          hooks.motion?.stop(false);
          open("study");
        }));
      return;
    }
    if(classroom) {
      body.append(action("打开主课堂",()=>hooks.classroomArea("live")),
        action("查看跨场馆实践",()=>hooks.classroomArea("missions")));
      return;
    }
    const correct = questions.filter((question, index) => progress.answers[index] === question.correct).length;
    body.append(element("p", `已到达 ${progress.visited.length}/${data.galleries.length} 个展区，答对 ${correct}/${questions.length} 题。`));
    if(local) body.append(action(rural?"打开十项实践":"打开八项实践",()=>open("practice")));
    questions.forEach((question, index) => {
      const list = element("fieldset", "");
      list.append(element("legend", question.prompt));
      question.answers.forEach((answer, value) => {
        const button = action(answer, () => {
          progress.answers[index] = value;
          save();
          open("study");
        });
        button.setAttribute("aria-pressed", String(progress.answers[index] === value));
        list.append(button);
      });
      if (index in progress.answers) {
        list.append(element("p", (progress.answers[index] === question.correct ? "正确。" : "再观察一下。") + question.explanation));
      }
      body.append(list);
    });
    body.append(element("h3", "已收藏展品"));
    for (const item of data.exhibits.filter(exhibit => progress.saved.includes(exhibit.id))) {
      body.append(action(item.title, () => showExhibit(item)));
    }
    body.append(action("重新开始实践", () => {
      progress = empty();
      save();
      visitedEntrance = false;
      navigate("entry");
      announce("本机参观任务已重新开始。");
    }));
  }
  function open(which) {
    clearPreview();
    disposePractice?.();
    disposePractice=null;
    if (panelName === which && !panel.hidden) panel.scrollTop = 0;
    panelName = which;
    heading.textContent = { map: "展馆地图", exhibits: "展品目录", guide: "讲解员", study: "参观任务", practice:"虚拟实践" }[which];
    body.replaceChildren();
    if(which==="practice"){
      const mark=(id,value=true)=>{progress.completed[id]=value;save()};
      if(rural) disposePractice=mountRuralPractice(body,data,hooks,progress.completed,mark);
      else disposePractice=mountLocalPractice(body,data,hooks,progress.completed,mark);
    }
    else ({map, exhibits, guide, study})[which]();
    panel.hidden = false;
  }

  for (const button of overlay.querySelectorAll("[data-ph-panel]")) {
    button.addEventListener("click", () => open(button.dataset.phPanel));
  }
  overlay.querySelector("[data-ph-close]").addEventListener("click", close);
  overlay.querySelector("[data-ph-home]").addEventListener("click", () => navigate("entry"));
  overlay.querySelector("[data-ph-quality]").addEventListener("change", event => hooks.quality(event.target.value));
  overlay.querySelector("[data-ph-fullscreen]").addEventListener("click", async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await overlay.parentElement.requestFullscreen();
    } catch {
      announce("此浏览器暂时无法进入全屏。");
    }
  });
  overlay.addEventListener("keydown", event => { if (event.key === "Escape") close(); });
  overlay.hidden = false;

  return {
    openPanel: open,
    navigate,
    track(position) {
      const door=data.entryTrigger || {minX:-1.6,maxX:1.6,minZ:17.4,maxZ:20.1};
      if (!visitedEntrance && position.x>door.minX && position.x<door.maxX && position.z>door.minZ && position.z<door.maxZ) arrive("entry", true);
      for (const gallery of data.galleries) {
        const [x,z] = gallery.arrival;
        if (Math.hypot(position.x-x,position.z-z) < 2 && chapter !== gallery.id) {
          arrive(gallery.id);
          break;
        }
      }
    },
  };
}
