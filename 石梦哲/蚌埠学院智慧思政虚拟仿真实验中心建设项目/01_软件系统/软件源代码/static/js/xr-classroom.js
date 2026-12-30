import { mountClassroomBoard } from "./xr-classroom-board.js";

function button(label, callback) {
  const node = document.createElement("button");
  node.type = "button";
  node.className = "button button-secondary";
  node.textContent = label;
  node.addEventListener("click", callback);
  return node;
}

export function setupClassroom(root, gallery, hooks) {
  const panel = root.querySelector("[data-classroom-live]");
  if (!panel || !gallery?.seats?.length) return null;
  const court = gallery.scene === "007";
  const lessons = JSON.parse(document.getElementById("xr-classroom-lessons").textContent);
  const seats = new Map(gallery.seats.map(seat => [seat.id, seat]));
  const select = panel.querySelector("[data-classroom-seat]");
  const status = panel.querySelector("[data-classroom-status]");
  const label = panel.querySelector("[data-classroom-lesson]");
  const hostControls = panel.querySelector("[data-classroom-host]");
  const isStudent = root.dataset.trackLearning === "1";
  let booked = "";
  let room = false;
  let seatsInUse = new Set();
  let version = -1;
  const board = mountClassroomBoard(panel,act);

  for (const seat of seats.values()) select.add(new Option(seat.title, seat.id));

  async function act(action, data={}) {
    try {
      const result = await hooks.request({action,...data});
      if (result.message) throw new Error(result.message);
      if (result.classroom) sync({classroom:result.classroom});
      return result;
    } catch (error) {
      status.textContent = error.message;
      return null;
    }
  }

  function seatView(id, seated) {
    const seat = seats.get(id);
    if (!seat) return;
    select.value = seat.id;
    hooks.focus(seated ? seat.eye : seat.view,seat.target,{seated});
  }

  async function sit(id) {
    if (!room) {
      status.textContent = "请先加入一个课堂房间。";
      panel.scrollIntoView({block:"nearest"});
      return;
    }
    const response = await act("seat",{seat_id:id});
    if (!response) return;
    booked = response.seat_id;
    seatView(booked,true);
    status.textContent = "已入座，" + seats.get(booked).title;
  }

  async function stand() {
    if (!booked) return;
    const previous = booked;
    if (await act("stand")) {
      booked = "";
      seatView(previous,false);
      status.textContent = "已起立并释放座位。";
    }
  }

  function sync(result, host) {
    if (Array.isArray(result.members)) {
      const self = result.members.find(member=>member.is_self);
      if (booked && !self?.seat_id) seatView(booked,false);
      booked = self?.seat_id || "";
      seatsInUse = new Set(result.members.filter(member=>!member.is_self && member.seat_id).map(member=>member.seat_id));
      for (const option of select.options) {
        option.disabled = seatsInUse.has(option.value);
        option.textContent = seats.get(option.value).title + (option.disabled ? " · 已占用" : "");
      }
      label.dataset.occupied = String(result.members.filter(member=>member.seat_id).length);
    }
    const state = result.classroom;
    if (!state || state.version < version) return;
    version = state.version;
    board.sync(state.board);
    const labels = court ? {ready:"等待主持教师开始庭审",active:"模拟庭审进行中",ended:"模拟庭审已结束"}
      : {ready:"等待主持教师开始",active:"课堂进行中",ended:"课堂已结束"};
    label.textContent = state.status === "active"
      ? `${labels.active} · ${state.page+1}/${lessons.length} ${lessons[state.page].title}`
      : labels[state.status];
    label.dataset.state = state.status;
    const lesson = state.status === "active" ? lessons[state.page] : null;
    panel.querySelector("[data-classroom-copy]").textContent = lesson?.text || "";
    if (court) hooks.evidence?.(lesson);
    for (const nav of hostControls?.querySelectorAll("button[data-page]") || []) {
      nav.disabled = state.status !== "active" || state.page === Number(nav.dataset.page);
    }
    if (host !== undefined) {
      board.setEnabled(room,host);
      if (hostControls) hostControls.hidden = !host;
    }
  }

  const previews = panel.querySelector("[data-classroom-preview]");
  previews.addEventListener("click",()=>seatView(select.value,true));
  panel.querySelector("[data-classroom-sit]")?.addEventListener("click",()=>sit(select.value));
  panel.querySelector("[data-classroom-stand]")?.addEventListener("click",stand);
  for (const node of hostControls?.querySelectorAll("button[data-action]") || []) {
    node.addEventListener("click",()=>act(node.dataset.action,{
      page:node.dataset.page === undefined ? undefined : Number(node.dataset.page),
    }));
  }

  board.setEnabled(false,false);
  return {
    room(connected) {
      room = connected;
      version = -1;
      if (connected) return;
      if (booked) seatView(booked,false);
      booked = "";
      sync({members:[],classroom:{status:"ready",version:0}},false);
      status.textContent = "";
    },
    sync,
    controls(item, target) {
      if (item.seat) {
        target.append(button("座位视角",()=>seatView(item.seat.id,true)));
        if (isStudent) target.append(button(item.seat.id===booked ? "起立" : "入座",
          ()=>item.seat.id===booked ? stand() : sit(item.seat.id)));
      }
      if (item.activity) target.append(button({
        control:court ? "打开模拟庭审" : "打开课堂控制",missions:"查看跨场馆实践",study:"打开学习入口",board:"打开协作白板",
      }[item.activity],()=>{
        const target = root.querySelector(`[data-classroom-${item.activity === "control" ? "live" : item.activity}]`);
        if (item.activity === "board") target.open = true;
        target?.scrollIntoView({block:"start",behavior:"smooth"});
      }));
    },
  };
}
