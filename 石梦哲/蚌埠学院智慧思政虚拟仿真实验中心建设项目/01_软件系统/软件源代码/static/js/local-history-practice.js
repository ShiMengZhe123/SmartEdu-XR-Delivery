export const localQuestions = [
  {prompt:"考古记录中应先确认什么？",answers:["层位及位置","把所有发现放在一起","先为符号指定含义"],correct:0,
    explanation:"记录发现物的位置与层位，解释需要结合上下文。"},
  {prompt:"木构装配时，应先怎样操作？",answers:["从侧面硬压","对准孔槽","先拆承重柱"],correct:1,
    explanation:"先确定榫头和槽口的对位，再沿安装方向装配。"},
  {prompt:"花鼓灯的表演要素包括哪些？",answers:["只有竹笛","只有静态服饰","歌舞和锣鼓"],correct:2,
    explanation:"花鼓灯综合了舞蹈、歌唱、锣鼓等表演形式。"},
];

export const localGuide = [
  ["欢迎","guide_welcome","欢迎参观地方历史文化馆。从淮河水系开始，可进入双墩考古、舟船桥梁和非遗展区。"],
  ["展区指引","guide_point","打开十区地图进入展厅。考古工作需要先记录位置，再观察和解释。"],
  ["讲解","guide_speak","陶器和编钟均为教学模型。请观察结构与陈列说明，再完成相应实践。"],
  ["结束","guide_finish","返回任务面板可查看本机完成数和答题结果。"],
];

const tasks = [
  {id:"dig", title:"虚拟考古发掘", exhibit:"old-probe", goal:"选择探方和工具，保留层位信息。",
   steps:[
     ["选择记录区",["展柜外侧","探方临记录标尺的一侧","把所有碎片放在同一处"],1,"选定带层位标尺的探方。"],
     ["清理表层浮土",["软毛刷","重锤","水枪"],0,"软毛刷适合示意清理。","archaeology_layers"],
     ["登记发现物",["记录位置及层位","直接装箱"],0,"记录位置和层位后完成登记。"],
   ]},
  {id:"repair", title:"陶器碎片修复", exhibit:"sherds", goal:"在教学配对板上旋转、拖拽陶片。",
   mode:"shards"},
  {id:"join", title:"传统榫卯建筑组装", exhibit:"joinery", goal:"依次观察屋面、孔槽和榫头。",
   steps:[
     ["获得内部视图",["先移开示意屋顶","先抽出承重柱"],0,"屋顶模型已进入拆解演示。","lh_roof","roof"],
     ["对齐构件",["让榫头对准卯口","任意旋转压入"],0,"对准后按竖向安装。","lh_joinery"],
     ["确认与复原",["检查就位和可逆复原","强行固定"],0,"可用动画复原查看安装前状态。"],
   ]},
  {id:"bells", title:"青铜编钟互动演奏", exhibit:"bells", goal:"敲击试验，辨别教学模拟音高。",
   mode:"bells"},
  {id:"farm", title:"传统农业生产", exhibit:"waterwheel", goal:"梳理整地、供水及粮食加工的关系。",
   steps:[
     ["选择平整表土的工具",["石磨","木耙","船桨"],1,"多齿木耙适合平整。",null,"rake"],
     ["选择灌溉动力",["编钟","水车","印章"],1,"叶片推动水车绕轴转动。","lh_waterwheel"],
     ["选择加工工具",["石磨","木船","墙体"],0,"研磨阶段使用上下磨盘。","lh_mill","mill"],
   ]},
  {id:"boat", title:"淮河传统舟船航行控制", exhibit:"old-boat", goal:"选择合适速度，观察路线并到达示意终点。",
   mode:"boat"},
  {id:"city", title:"城市历史变迁", exhibit:"old-city", goal:"比较沙盘中的街区与铁路。",
   steps:[
     ["观察交通组团出现的顺序",["播放交通演变示意","跳过观察"],0,"依次观察道路与交通部件。","local_city_history"],
     ["观察铁路接入",["切换轨道车辆近看","以车窗数量确定年代"],0,"沿轨道看到客车经过。","lh_train","rail"],
     ["选择恰当的历史判断",["用示意模型直接认定真实年代","用档案与时间线交叉核对"],1,"模型用于比较结构，史实需由资料证明。"],
   ]},
  {id:"folk", title:"花鼓灯非遗文化体验", exhibit:"stage", goal:"从服饰、锣鼓及表演场地辨别花鼓灯。",
   steps:[
     ["对照服饰结构",["观察衣袖、衣襟与裙层","观察铁路转向架"],0,"观察原创服饰模型，再对照授权史料。",null,"costume"],
     ["辨别打击乐器",["铜锣","槽口","木犁"],0,"铜锣依靠受击振动发声。","lh_gong","gong"],
     ["选择表演要素",["舞蹈、歌唱与锣鼓","只有铜器陈列"],0,"花鼓灯综合多种表演形式。"],
   ]},
];

export function mountLocalPractice(body, data, hooks, completed, mark) {
  const make=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text});
  const button=(text,action)=> {
    const control=make("button",text);
    control.type="button";
    control.addEventListener("click",action);
    return control;
  };
  const exhibit=new Map(data.exhibits.map(item=>[item.id,item]));
  const openExhibit=id=> {
    const row=exhibit.get(id);
    if (row) hooks.focus(row.view,row.position);
  };
  const selectClip=id=>id && hooks.motion.selectById("base-scene",id,"",true);
  const play=id=>{if(selectClip(id)) hooks.motion.start(false)};
  function menu() {
    body.replaceChildren(make("p",`本机已完成 ${Object.keys(completed).length} / ${tasks.length} 项。`));
    for(const item of tasks) body.append(button(item.title+(completed[item.id] ? " · 已完成" : ""),()=>open(item)));
  }
  function open(item) {
    openExhibit(item.exhibit);
    const updated=make("p","");
    updated.setAttribute("role","status");
    const exercise=make("div","");
    body.replaceChildren(make("h3",item.title),make("p",item.goal),
      button("返回实践清单",()=>{hooks.motion.endTask();menu()}),
      button("重置实验",()=>{hooks.motion.endTask();open(item)}),exercise,updated);
    const report=text=>{updated.textContent=text};
    const finish=text=>{hooks.motion.endTask(true);mark(item.id);report(text+" 已保存本机学习记录。")};
    if(item.mode==="shards") {
      const field=make("div","");
      field.className="lh-shards";
      const angles=[0,0,0], pairs=new Set();
      const required=[45,90,0];
      let picked=0;
      for(let i=0;i<3;i++){
        const shard=button("陶片 "+(i+1),()=>{picked=i;report("已选中陶片 "+(i+1))});
        shard.draggable=true;
        shard.addEventListener("dragstart",event=>{picked=i;event.dataTransfer.setData("text/plain",String(i))});
        field.append(shard);
        const symbol=["弧口","折边","平边"][i];
        const trySlot=()=>{
          if(picked!==i||angles[i]!==required[i]){report("边缘或角度不匹配，请调整。");return}
          pairs.add(i);
          shard.disabled=true;
          slot.disabled=true;
          if(pairs.size===3){play("lh_sherds");finish("三片已吸附，播放三维配对演示。")}
          else report(`已吸附 ${pairs.size}/3。`);
        };
        const slot=button(`槽位 ${i+1} · ${symbol} ${required[i]}°`,trySlot);
        slot.addEventListener("dragover",event=>event.preventDefault());
        slot.addEventListener("drop",event=>{event.preventDefault();trySlot()});
        field.append(slot);
      }
      exercise.append(make("p","陶片 1 为弧口，2 为折边，3 为平边。选中陶片旋转后拖入对应槽位，也可点击槽位。"),
        button("旋转选中陶片 45°",()=>{
          if(pairs.has(picked))return;
          angles[picked]=(angles[picked]+45)%360;
          field.children[picked*2].style.setProperty("--shard-angle",angles[picked]+"deg");
          report(`陶片 ${picked+1} 当前角度 ${angles[picked]}°`);
        }),field);
      return;
    }
    if(item.mode==="bells") {
      const played=new Set();
      exercise.append(make("p","音色为浏览器合成。依次试敲四具，辨认最低音。"));
      for(const [i,frequency] of [262,330,392,523].entries()){
        exercise.append(button("敲击 "+(i+1),async()=>{
          if(!window.AudioContext){report("浏览器不支持合成音色。");return}
          const audio=new AudioContext();
          try{
            await audio.resume();
            const gain=audio.createGain(), note=audio.createOscillator();
            const now=audio.currentTime;
            note.frequency.value=frequency;
            note.type="triangle";
            gain.gain.setValueAtTime(.14,now);
            gain.gain.exponentialRampToValueAtTime(.001,now+.72);
            note.connect(gain).connect(audio.destination);
            note.onended=()=>audio.close();
            note.start(now);
            note.stop(now+.73);
            if(selectClip("lh_bells")){
              hooks.motion.seek(i*.55+.57);
            }
            played.add(i);
            report("已敲击 "+played.size+"/4。");
          }catch{ await audio.close();report("当前浏览器无法播放合成音色。"); }
        }));
      }
      for(let i=0;i<4;i++)exercise.append(button((i+1)+" 号最低",()=>{
        if(played.size<4)report("请先敲击全部四具。");
        else if(i!==0)report("再比较 1 号和选中的音高。");
        else finish("音高判别正确。");
      }));
      return;
    }
    if(item.mode==="boat"){
      const compass=make("p","请选择速度和舵向。");
      let position=0,speed=1,heading=0;
      const dial=make("select","");
      dial.setAttribute("aria-label","航行速度");
      for(const value of [.5,1,2]) dial.append(new Option(value+" 倍",value));
      dial.value="1";
      dial.onchange=()=>{speed=Number(dial.value)};
      const seek=()=>{
        if(!selectClip("boat_route")) return;
        hooks.motion.seek(position);
      };
      exercise.append(dial,compass);
      for (const [text,value] of [["左舵",-1],["回正",0],["右舵",1]]) exercise.append(button(text,()=>{
        heading=value;
        compass.textContent="当前舵向："+text+"。";
      }));
      exercise.append(button("沿航线前进",()=>{
        if(heading!==0){report("当前演练沿既有航线，先回正再驶入下一航段。");return}
        position=Math.min(4,position+.72*speed);
        seek();
        report("航段进度 "+Math.round(position/4*100)+"%。");
        if(position===4)finish("已到达示意终点。");
      }));
      return;
    }
    function step(index) {
      const [prompt,choices,answer,feedback,clip,asset]=item.steps[index];
      exercise.replaceChildren(make("h4",`${index+1}/${item.steps.length} ${prompt}`));
      choices.forEach((choice,value)=>exercise.append(button(choice,()=>{
        if(value!==answer){report("选择不符合当前操作，重新观察后再试。");return}
        if(asset)openExhibit(asset);
        if(clip)play(clip);
        if(index+1===item.steps.length){
          exercise.replaceChildren(make("p","实验已完成。"));
          finish(feedback);
        }else{
          report(feedback);
          step(index+1);
        }
      })));
    }
    step(0);
  }
  menu();
  return () => hooks.motion.endTask();
}
