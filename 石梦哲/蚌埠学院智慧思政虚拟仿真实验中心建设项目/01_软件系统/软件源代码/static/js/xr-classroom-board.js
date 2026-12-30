export function mountClassroomBoard(panel, request) {
  const field = panel.querySelector("[data-classroom-board]");
  const canvas = field.querySelector("canvas");
  const ink = field.querySelector("select");
  const context = canvas.getContext("2d");
  const status = field.querySelector("p");
  let strokes = [];
  let draft = null;
  let pending = false;
  let enabled = false;
  let hostCanClear = false;

  function paint(stroke) {
    const eraser = stroke.color === "erase";
    context.globalCompositeOperation = eraser ? "destination-out" : "source-over";
    context.strokeStyle = eraser ? "#000" : stroke.color;
    context.lineWidth = eraser ? 22 : 4;
    context.lineCap = context.lineJoin = "round";
    context.beginPath();
    for (const [index, point] of stroke.points.entries()) {
      const [x,y] = point.map((value,axis)=>value*(axis ? canvas.height : canvas.width));
      if (index === 0) context.moveTo(x,y);
      else context.lineTo(x,y);
    }
    context.stroke();
    context.globalCompositeOperation = "source-over";
  }

  function render() {
    context.clearRect(0,0,canvas.width,canvas.height);
    strokes.forEach(paint);
    if (draft) paint(draft);
  }

  function point(event) {
    const bounds = canvas.getBoundingClientRect();
    return [(event.clientX-bounds.left)/bounds.width, (event.clientY-bounds.top)/bounds.height]
      .map(value=>Number(Math.min(1,Math.max(0,value)).toFixed(4)));
  }

  async function publish(action, data={}) {
    if (pending || !enabled) return;
    pending = true;
    const result = await request(action,data);
    pending = false;
    status.textContent = result ? "板书已保存到当前房间。" : "板书操作失败，请查看课堂提示。";
    draft = null;
    render();
  }

  canvas.addEventListener("pointerdown", event=>{
    if (!enabled || pending || event.button!==0) return;
    canvas.setPointerCapture(event.pointerId);
    draft = {color:ink.value,points:[point(event)]};
  });
  canvas.addEventListener("pointermove", event=>{
    if (!draft || pending || draft.points.length>=160) return;
    draft.points.push(point(event));
    render();
  });
  canvas.addEventListener("pointerup", event=>{
    if (!draft || pending) return;
    if(draft.points.length<160) draft.points.push(point(event));
    publish("draw",{stroke:draft});
  });
  canvas.addEventListener("pointercancel",()=>{
    if (pending) return;
    draft = null;
    render();
  });
  field.querySelector("[data-board-undo]").addEventListener("click",()=>publish("undo"));
  field.querySelector("[data-board-clear]").addEventListener("click",()=>publish("clear"));
  return {
    sync(board) { strokes = board || []; render(); },
    setEnabled(active,host) {
      if (enabled === active && hostCanClear === host) {
        if (!active && !status.textContent) status.textContent = "加入课堂房间后可协作书写。";
        return;
      }
      enabled = active;
      hostCanClear = host;
      ink.disabled = !active;
      field.querySelector("[data-board-undo]").disabled = !active;
      field.querySelector("[data-board-clear]").disabled = !host;
      canvas.style.cursor = active ? "crosshair" : "default";
      if (!active) status.textContent = "加入课堂房间后可协作书写。";
      else status.textContent = "";
    },
  };
}
