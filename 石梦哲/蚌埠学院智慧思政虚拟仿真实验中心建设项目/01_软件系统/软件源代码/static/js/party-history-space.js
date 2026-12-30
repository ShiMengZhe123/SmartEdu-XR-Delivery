import * as THREE from "three";

const shapes = {
  board: "M4 5h16v14H4z M8 9h8m-8 4h8m-8 3h5",
  exhibit: "M12 3l8 4.5v9L12 21l-8-4.5v-9z M4 7.5l8 4.5 8-4.5M12 12v9",
  motion: "M9 5l11 7-11 7z",
  guide: "M5 5h14v11h-8l-4 4v-4H5z M8 9h8m-8 3h5",
  info: "M12 10v7m0-10v.1 M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0",
};
const names = {board:"教学展板", exhibit:"教学示意展品", motion:"动态展项", guide:"现场讲解员", info:"场馆导览"};
const links = {
  "foyer-intro":"ADV_BookLeaf", "history-overview":"GRP_ZONE_HISTORY",
  "history-document":"ASSET_V3_SCROLLCASE", "achievement-overview":"GRP_ZONE_ACHIEVEMENT",
  "achievement-document":"ASSET_achievement_cabinet_1", "special-overview":"GRP_ZONE_SPECIAL",
  "special-document":"ASSET_special_cabinet_1", "digital-overview":"GRP_ZONE_DIGITAL",
  "digital-document":"ASSET_digital_cabinet_1", "digital-task":"ASSET_DIGITAL_CONSOLE",
  "exhibit-documents":"ASSET_V3_BOOKCASE", "exhibit-scroll":"ASSET_V3_SCROLLCASE",
  "exhibit-model":"ASSET_V3_MODELCASE", "exhibit-pottery":"ASSET_V3_POTTERYCASE",
  "ph-entry":"PH_EntranceDoors", "ph-guide":"PHGuide:DH_chest",
};
const cabinetParts = {
  "exhibit-documents":"V3_BookCase", "exhibit-scroll":"V3_ScrollCase",
};
const movingAnchors = {
  "history-document":"V3_ScrollCase_ScrollL", "exhibit-scroll":"V3_ScrollCase_ScrollL",
  "exhibit-documents":"ADV_CabinetLid", "ph-entry":"PH_DoorRight",
};
const periods = [
  "", "近代", "1919 年", "近代", "1921 年", "1921 年", "早期革命实践", "革命历程",
  "1934–1936 年", "1935 年", "抗日战争时期", "延安时期", "解放战争时期", "1949 年",
  "社会主义建设时期", "社会主义建设时期", "改革开放时期", "改革开放时期", "", "", "新时代",
];
const localSources = {
  archaeology:["双墩考古公开资料","https://www.huaishang.gov.cn/zfxxgk/public/24381/51212677.html"],
  folk:["蚌埠花鼓灯国家级名录","https://www.ihchina.cn/project_details/12887.html"],
  boats:["淮上区文物及地方概况","https://www.huaishang.gov.cn/zfxxgk/public/24491/49649210.html"],
  practice:["双墩、钟离考古公开资料","https://www.mct.gov.cn/whzx/qgwhxxlb/ah/201908/t20190819_845781.htm"],
};

export function mountPartySpace(root, data, hotspots, camera, model, motion, hooks) {
  const layer = root.querySelector("[data-party-space]");
  const tray = layer.querySelector("[data-space-markers]");
  const card = layer.querySelector("[data-space-card]");
  const line = layer.querySelector("[data-space-line]");
  const reader = layer.querySelector("[data-space-reader]");
  const boards = new Map((data.boards || []).map(board => [board.id, board]));
  const exhibitInfo = new Map(data.exhibits.filter(item => !item.legacy).map(item => [(data.assetPrefix || "lh-")+item.id,item]));
  const actions = [];
  const records = new Map();
  const pickOwners = new Map();
  const occluders = [];
  const movingMeshes = [];
  const origin = new THREE.Vector3(), world = new THREE.Vector3(), projected = new THREE.Vector3();
  const direction = new THREE.Vector3(), ndc = new THREE.Vector2(), intersection = new THREE.Vector3();
  const ray = new THREE.Raycaster();
  const scratchBox = new THREE.Box3();
  const svgNs = "http://www.w3.org/2000/svg";
  let selected, nextOcclusion = 0, disposePreview, syncMotion = () => {};
  let opener;
  let cardPlacement;
  const descendants = (node, parent) => {
    for (let current=node; current; current=current.parent) if (current===parent) return true;
    return false;
  };
  const modelNode = name => model.getObjectByName(name) || model.getObjectByName(name?.replace(":", ""));
  const control = (text, run) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = text;
    button.addEventListener("click", run);
    return button;
  };
  const text = (tag, value) => {
    const node = document.createElement(tag);
    node.textContent = value;
    return node;
  };

  const seats = new Map((data.seats || []).map(seat=>[(data.assetPrefix||"")+seat.id,seat]));
  model.updateWorldMatrix(true,true);
  const guide = modelNode("ADV_PHGuide");
  function record(hotspot, extra = {}) {
    const seat = seats.get(hotspot.id);
    if (seat) extra = {...extra,node:seat.node,view:seat.view,anchor:seat.position,seat};
    const boardId = Number(hotspot.id.match(/^board-(\d+)-|^se-scene-(?:002|003|004|005|006|007|009|010)-topic-(\d+)$/)?.slice(1).find(Boolean));
    const board = boards.get(boardId);
    const boundNode = modelNode(board?.node || extra.node || data.links?.[hotspot.id] || links[hotspot.id]);
    const markNode = modelNode(extra.anchorNode || movingAnchors[hotspot.id]) || boundNode;
    const isGuide = hotspot.id === "ph-guide" || extra.kind === "guide";
    const owner = board ? boundNode?.parent : hotspot.id==="ph-guide" ? guide : boundNode;
    const kind = board ? "board" : isGuide ? "guide" :
      (hotspot.animation_id || cabinetParts[hotspot.id]) ? "motion" : extra.node ? "exhibit" : "info";
    world.fromArray(board?.anchor || extra.anchor || hotspot.position);
    if (markNode && kind === "guide") {
      markNode.getWorldPosition(world);
      world.y += .07;
      world.z += .26;
    } else if (markNode && !extra.anchor && (extra.node || kind === "motion")) {
      scratchBox.setFromObject(markNode);
      if (!scratchBox.isEmpty()) {
        scratchBox.getCenter(world);
        world.y = Math.min(scratchBox.max.y+.075, world.y+.36);
      }
    }
    const local = markNode ? markNode.worldToLocal(world.clone()) : world.clone();
    const item = {...extra, ...hotspot, kind, board, period:board && !data.scene && periods[board.id-1], markNode, owner, local, visible:false};
    const marker = control("", () => open(item.id));
    const svg = document.createElementNS(svgNs,"svg");
    svg.setAttribute("viewBox","0 0 24 24");
    const glyph = document.createElementNS(svgNs,"path");
    glyph.setAttribute("d", shapes[kind]);
    svg.append(glyph);
    marker.append(svg);
    marker.title = item.label;
    marker.setAttribute("aria-label", item.label);
    marker.setAttribute("aria-pressed", "false");
    marker.dataset.spaceId = item.id;
    marker.hidden = true;
    item.marker = marker;
    records.set(item.id,item);
    tray.append(marker);
    if (owner && !pickOwners.has(owner)) pickOwners.set(owner,item);
  }
  for (const hotspot of hotspots) record(hotspot,exhibitInfo.get(hotspot.id));
  for (const exhibit of data.exhibits.filter(item => !data.scene || item.legacy)) record({
    id:"exhibit-"+exhibit.id,label:exhibit.title,content:exhibit.description,position:exhibit.position,animation_id:exhibit.motion,
  }, exhibit);
  const theme = modelNode("PH_CentralBook");
  if (theme) {
    const position = new THREE.Box3().setFromObject(theme).getCenter(new THREE.Vector3()).toArray();
    record({id:"ph-theme-book",label:"中央主题书卷",content:"观察两侧弧形页片、书脊和承托结构。",position},
      {node:theme.name,source:"原创结构教学示意"});
  }
  const animatedNames = new Set(motion.items.flatMap(entry => entry.clip.tracks.map(track => track.name.split(".")[0])));
  model.traverse(mesh => {
    if (!mesh.isMesh || !mesh.visible || !mesh.geometry.attributes.position) return;
    const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
    if (materials.every(mat => mat.transparent)) return;
    let animated=false;
    for (let node=mesh; node && !animated; node=node.parent) animated=animatedNames.has(node.name);
    const dynamic = mesh.isSkinnedMesh || animated || Boolean(guide && descendants(mesh,guide));
    if (dynamic) movingMeshes.push(mesh);
    else {
      mesh.geometry.computeBoundingBox();
      occluders.push({mesh, box:mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld)});
    }
  });

  function location(item) {
    world.copy(item.local);
    item.markNode?.localToWorld(world);
    return world;
  }
  function obstruction(item, eye = origin, target = location(item)) {
    direction.copy(target).sub(eye);
    const distance = direction.length();
    if (distance < .15) return false;
    ray.set(eye,direction.multiplyScalar(1/distance));
    ray.far = distance-.07;
    const shortlist = occluders.filter(({mesh,box}) => mesh !== item.owner && !descendants(mesh,item.owner) &&
      ray.ray.intersectBox(box,intersection) && intersection.distanceTo(eye)<ray.far).map(entry => entry.mesh);
    for (const mesh of movingMeshes) if (!descendants(mesh,item.owner)) shortlist.push(mesh);
    return ray.intersectObjects(shortlist,false).length>0;
  }
  function playbackAnchor(entry) {
    const item = records.get(entry.meta.hotspot_id);
    const {id, asset_id: assetId, focus} = entry.meta;
    const guide = item?.kind === "guide" || assetId === "DigitalStation" && id.startsWith("classroom_");
    const owner = item?.owner || modelNode(assetId);
    if (!focus?.target && !item) return null;

    // Prefer the exhibit's existing viewing marker for the cabinet, outdoor and split assets.
    // Legacy room-level hotspots still use the animation manifest's more specific target.
    const point = item && (guide || item.anchor || (item.anchorNode && id !== "rv_wind") || !focus?.target ||
      ["foyer-intro", "history-document"].includes(item.id))
      ? location(item).clone()
      : entry.model.localToWorld(new THREE.Vector3().fromArray(focus.target));
    const box = owner && scratchBox.setFromObject(owner);
    const size = box && box.getSize(new THREE.Vector3());
    if (item?.id === "rv-orchard" && item.view && box && !box.isEmpty()) {
      // The orchard center is inside the fenced field. Measure from the edge facing the viewing path.
      box.clampPoint(new THREE.Vector3(...item.view), point);
      point.y = Math.min(point.y, 1.8);
    }
    const node = owner || item?.markNode;
    const local = node ? node.worldToLocal(point.clone()) : point;
    const horizontalSize = size ? Math.max(size.x, size.z) : 0;
    const kind = guide ? "guide" : horizontalSize >= 3 ? "large" : horizontalSize > 0 && horizontalSize <= 1 ? "small" : "exhibit";
    return {
      kind,
      primary: item?.animation_id,
      locate(target) {
        target.copy(local);
        node?.localToWorld(target);
      },
      visible(eye, target) {
        return !obstruction({owner}, eye, target);
      },
    };
  }

  function close({restoreFocus = false} = {}) {
    if (reader.open) reader.close();
    disposePreview?.();
    disposePreview = null;
    if (selected) selected.marker.setAttribute("aria-pressed","false");
    selected = null;
    cardPlacement=null;
    opener = restoreFocus && opener?.isConnected && !opener.hidden ? opener : null;
    if (opener) opener.focus({preventScroll:true});
    card.hidden = true;
    line.hidden = true;
  }
  function showReader(item, image = false) {
    const title = text("h2", item.label);
    const header = document.createElement("header");
    header.append(title,control("关闭", () => reader.close()));
    reader.replaceChildren(header,text("p",item.content));
    if (image && item.board?.image) {
      const full = document.createElement("img");
      full.src = item.board.image;
      full.alt = item.label + "完整图文展板";
      reader.append(full);
      const adjacent = [...records.values()].filter(row => row.board && Math.abs(row.board.id-item.board.id)===1);
      for (const next of adjacent) reader.append(control(next.label,() => showReader(next,true)));
      reader.append(control("打开参观答题", () => { reader.close(); close(); hooks.panel("study"); }));
    } else if (item.source) reader.append(text("p",item.source));
    if (data.scene==="010" && localSources[item.zone]) {
      const [label,href]=localSources[item.zone];
      const source=text("a",label);
      Object.assign(source,{href,target:"_blank",rel:"noopener noreferrer"});
      reader.append(source);
    }
    if (!reader.open) reader.showModal();
  }
  function motionControls(item, host) {
    const ids = new Set(motion.items.filter(entry => entry.object === (item.owner_object_id || "base-scene") &&
      (entry.meta.hotspot_id===item.id || entry.meta.id===item.animation_id ||
       entry.meta.asset_id===cabinetParts[item.id])).map(entry => entry.meta.id));
    if (!ids.size) return () => {};
    const choices = document.createElement("select");
    choices.setAttribute("aria-label", item.kind==="guide" ? "讲解主题" : "动画片段");
    const object = item.owner_object_id || "base-scene";
    for (const entry of motion.items.filter(entry => entry.object===object && ids.has(entry.meta.id))) {
      choices.append(new Option(entry.meta.title,entry.meta.id));
    }
    const defaultClip = item.kind === "guide"
      ? [...ids].find(id => /_welcome$|^classroom_talk$/.test(id))
      : item.animation_id;
    if (ids.has(defaultClip)) choices.value=defaultClip;
    const getActive = () => motion.active?.object===object && motion.active.meta.id===choices.value;
    const play = control("播放", () => {
      if (!getActive()) motion.selectById(object,choices.value);
      motion.toggle();
    });
    const restore = control("复原", () => {
      if (!getActive()) motion.selectById(object,choices.value);
      motion.stop();
    });
    const speed = document.createElement("select");
    speed.setAttribute("aria-label","播放速度");
    for (const value of [0.5,1,1.5,2]) speed.append(new Option(value+" 倍",value));
    speed.value="1";
    const loop = document.createElement("input");
    loop.type="checkbox";
    const loopLabel = text("label","循环");
    loopLabel.prepend(loop);
    const notes=text("small","");
    const options=() => {
      const meta=motion.items.find(entry=>entry.object===object && entry.meta.id===choices.value)?.meta;
      notes.textContent=(meta?.steps || []).join(" · ");
    };
    choices.addEventListener("change", () => { motion.selectById(object,choices.value); options(); });
    function configure() {
      if (!getActive()) motion.selectById(object,choices.value);
      motion.speed.value=speed.value;
      motion.loop.checked=loop.checked;
      motion.setOptions();
    }
    speed.addEventListener("change",configure);
    loop.addEventListener("change",configure);
    host.append(choices,play,restore,speed,loopLabel,notes);
    options();
    return () => {
      if (motion.active?.object===object && ids.has(motion.active.meta.id) &&
          !(item.kind === "guide" && motion.active.display && /_idle$/.test(motion.active.meta.id)) &&
          choices.value!==motion.active.meta.id) {
        choices.value=motion.active.meta.id;
        options();
      }
      const current=motion.stateFor(object,choices.value);
      play.textContent=current?.status==="playing" ? "暂停" : current?.status==="paused" && current.action.time<current.clip.duration-.01 ? "继续" : "播放";
      restore.disabled=!current || current.status==="stopped";
      if (current) {
        speed.value=String(current.playbackSpeed);
        loop.checked=current.looping;
      }
    };
  }
  function open(id, source) {
    const item = records.get(id);
    if (!item) return false;
    if (selected===item && !source) { close(); return true; }
    close();
    opener=source || item.marker;
    selected=item;
    if (source) {
      const pos=location(item).clone();
      const isMotion=item.kind==="motion";
      const clipFocus=isMotion && motion.items.find(entry => entry.meta.id===(item.animation_id ||
        (item.id==="exhibit-documents" ? "document_cabinet_open" : "document_open")))?.meta.focus;
      const views=[];
      if (item.view) views.push(item.view);
      if (data.scene==="009" && item.id==="009-villagecourt") {
        views.unshift([-5.4,2.21,-.85],[-7.7,2.6,-.90]);
      }
      if (item.board?.position) views.push(item.board.position);
      if (item.kind==="guide" && !item.view) views.push([1.43,1.51,16.90]);
      if (clipFocus?.position) views.push(clipFocus.position);
      if (item.board || item.owner) {
        const facing = pos.x<0 ? 1 : -1;
        for(const distance of [3.15,2.7,3.65,2.05,4.3]) {
          for(const offset of [.38,-.55,1.12,-1.12,0]) {
            views.push([pos.x+facing*distance,1.82,pos.z+offset]);
            views.push([pos.x+facing*distance,2.24,pos.z+offset]);
          }
        }
      }
      const observation=new THREE.Vector3();
      if (!views.some(view => !obstruction(item,observation.fromArray(view)) &&
          hooks.focus(view,pos.toArray()))) hooks.focusHotspot(item);
    }
    hooks.onOpen(item);
    item.marker.setAttribute("aria-pressed","true");
    const header=document.createElement("div");
    header.className="party-space-heading";
    const dismiss=control("×", () => close({restoreFocus:true}));
    dismiss.setAttribute("aria-label","关闭展品信息");
    header.append(text("h2",item.label),dismiss);
    const meta=text("p",[names[item.kind],item.period || (item.kind==="exhibit" ? "结构示意" : "")].filter(Boolean).join(" · "));
    meta.className="party-space-meta";
    const buttons=document.createElement("div");
    buttons.className="party-space-actions";
    buttons.append(control(item.board?.image ? "阅读图文" : "详细资料",() => showReader(item,Boolean(item.board?.image))));
    const inspectable = item.node || (item.kind==="motion" && item.owner?.name);
    if (inspectable) buttons.append(control("观察展品",() => {
      disposePreview?.();
      const head=document.createElement("header");
      head.append(text("h2",item.label),control("关闭",() => reader.close()));
      const previewHost=document.createElement("div");
      previewHost.className="party-history-preview";
      reader.replaceChildren(head,previewHost);
      if (!reader.open) reader.showModal();
      disposePreview=hooks.preview(inspectable,previewHost);
      if (!disposePreview) previewHost.replaceChildren(text("p","展品模型暂不可用。"));
    }));
    if (item.kind==="guide") {
      buttons.append(control("导览地图",() => { close(); hooks.panel("map"); }),
        control("参观问答",() => { close(); hooks.panel("study"); }));
    }
    if (item.panel) buttons.append(control(item.panel==="map" ? "打开导览地图" : "打开研学任务",() => {
      close(); hooks.panel(item.panel);
    }));
    if (data.scene==="003" && item.id==="003-spirallantern") {
      const topics = [
        ["foundation",13], ["mountain",14], ["march",15], ["yanan",16],
        ["xibaipo",17], ["volunteer",18], ["science",19], ["newera",20],
      ];
      buttons.append(control("专题与图文",()=>{
        const head=document.createElement("header");
        head.append(text("h2","专题与图文"),control("关闭",()=>reader.close()));
        reader.replaceChildren(head);
        for (const [id,number] of topics) {
          const gallery=data.galleries.find(row=>row.id===id);
          const board=[...records.values()].find(row=>row.board?.id===number);
          if (!gallery || !board) continue;
          const row=document.createElement("p");
          row.append(
            control("前往"+gallery.label,()=>{close();hooks.navigate(id);}),
            control("阅读"+board.label,()=>showReader(board,true)),
          );
          reader.append(row);
        }
        if (!reader.open) reader.showModal();
      }));
    }
    const stage = root.querySelector("[data-ai-scene]");
    if (stage?.dataset.aiScene) {
      const url = new URL("/ai/", window.location.origin);
      url.searchParams.set("scene", stage.dataset.aiScene);
      if (hotspots.some(hotspot => hotspot.id === item.id)) url.searchParams.set("hotspot", item.id);
      const link = text("a", item.kind === "guide" ? "打开文字问答" : "向教学助手提问");
      link.href = url.pathname + url.search;
      link.target = "_blank";
      link.rel = "noopener";
      buttons.append(link);
    }
    hooks.classroomControls?.(item,buttons);
    syncMotion=motionControls(item,buttons);
    card.replaceChildren(header,meta,text("p",item.content || item.label),buttons);
    card.dataset.itemId=id;
    nextOcclusion=0;
    return true;
  }
  reader.addEventListener("close",() => { disposePreview?.(); disposePreview=null; });
  layer.addEventListener("pointerdown",event => event.stopPropagation());
  layer.addEventListener("keydown",event => {
    if (event.key==="Escape" && !reader.open) { event.stopPropagation(); close({restoreFocus:true}); }
  });
  layer.hidden=false;

  function project(item,width,height) {
    location(item);
    const distance=origin.distanceTo(world);
    direction.copy(world).sub(origin);
    if (direction.dot(camera.getWorldDirection(projected))<=0 || distance>(item===selected ? 15 : 10)) return null;
    projected.copy(world).project(camera);
    if (projected.z<-1 || projected.z>1 || Math.abs(projected.x)>1 || Math.abs(projected.y)>1) return null;
    return {item,distance,x:(projected.x+1)*width/2,y:(1-projected.y)*height/2};
  }
  function update(now) {
    const {clientWidth:width,clientHeight:height}=layer;
    if (!width || !height) return;
    camera.updateMatrixWorld();
    camera.getWorldPosition(origin);
    actions.length=0;
    const refresh=now>=nextOcclusion;
    if (refresh) nextOcclusion=now+125;
    for (const item of records.values()) {
      const point=project(item,width,height);
      if (point) actions.push(point);
      else item.marker.hidden=true;
    }
    actions.sort((a,b)=>a.distance-b.distance);
    const shown=[];
    for (const point of actions) {
      const {item,x,y}=point;
      if (refresh) item.visible=false;
      const place=shown.length<8 && y>50 && shown.every(other=>Math.hypot(other.x-x,other.y-y)>38);
      if (refresh && (place || item===selected)) item.visible=!obstruction(item);
      const visible=place && item.visible;
      item.marker.hidden=!visible;
      if (visible) {
        shown.push(point);
        item.marker.style.transform=`translate3d(${x}px,${y}px,0) translate(-50%,-50%)`;
      }
    }
    if (!selected) return;
    const point=actions.find(p=>p.item===selected);
    card.hidden=!point || !selected.visible;
    line.hidden=card.hidden;
    if (card.hidden) return;
    syncMotion();
    const w=card.offsetWidth,h=card.offsetHeight;
    const clamp=THREE.MathUtils.clamp;
    const side=point.x>width/2 ? -1 : 1;
    const above=selected.kind==="board" && point.y-h-30>=58;
    const holding=cardPlacement && card.matches(":hover, :focus-within");
    const left = point.x + (above ? -w*.5 : side===1 ? 28 : -w-28);
    const top = above ? point.y-h-24 : point.y-h*.20;
    // Breathing and small skeletal movements should not move the click target.
    // The connector still follows the precise model position every frame.
    const settled = cardPlacement && Math.hypot(left-cardPlacement.x,top-cardPlacement.y) < 4;
    const x=clamp(holding || settled ? cardPlacement.x : Math.round(left),8,width-w-8);
    const y=clamp(holding || settled ? cardPlacement.y : Math.round(top),58,Math.max(58,height-h-10));
    cardPlacement={x,y};
    card.style.transform=`translate3d(${x}px,${y}px,0)`;
    const toX=above && !holding ? clamp(point.x,x+12,x+w-12) : point.x<x+w/2 ? x : x+w;
    const toY=above && !holding ? y+h : clamp(point.y,y+12,y+h-12);
    line.style.transform=`translate3d(${point.x}px,${point.y}px,0) rotate(${Math.atan2(toY-point.y,toX-point.x)}rad)`;
    line.style.width=`${Math.hypot(toX-point.x,toY-point.y)}px`;
  }
  function click(event, canvas) {
    if (reader.open) return;
    const rect=canvas.getBoundingClientRect();
    ndc.set((event.clientX-rect.left)/rect.width*2-1,1-(event.clientY-rect.top)/rect.height*2);
    ray.setFromCamera(ndc,camera);
    ray.far=15;
    const objects=occluders.filter(({box})=>ray.ray.intersectBox(box,intersection) &&
      intersection.distanceTo(ray.ray.origin)<ray.far).map(entry=>entry.mesh);
    const hit=ray.intersectObjects([...objects,...movingMeshes],false)[0];
    for (let node=hit?.object; node; node=node.parent) {
      if (pickOwners.has(node)) { open(pickOwners.get(node).id); return; }
    }
    close();
  }
  return {open,close,update,click,playbackAnchor};
}
