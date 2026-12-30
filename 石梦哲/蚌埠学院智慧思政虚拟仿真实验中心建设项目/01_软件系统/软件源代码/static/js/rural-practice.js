export const ruralQuestions = [
  {prompt:"田间支渠的用途是什么？",answers:["分配来水","切断道路","增加车辆转速"],correct:0,
    explanation:"支渠将主渠供水分配到田床。"},
  {prompt:"加工作业为何要在包装前称重？",answers:["替代清洗","核对规格与净重","替代检验"],correct:1,
    explanation:"称重结果可用于在包装前核对规格。"},
  {prompt:"进入模拟设备操作前应完成什么？",answers:["拆掉车轮","取消所有限速","查看路线与操作提示"],correct:2,
    explanation:"先查看设备范围及路线，再按提示完成练习。"},
];
export const ruralGuide = [
  ["欢迎","rv_guide_welcome","从成果馆出发，沿主通道可进入室外村庄。"],
  ["农业技术员","rv_tech_point","从温室通风、遮阳、滴灌、补光入手，先查看目标，再操作。"],
  ["乡村村民","rv_resident_speak","果园的栈道和生产区分开，参观时沿通道观察果树。"],
  ["结束","rv_guide_finish","返回任务面板查看已完成实践和答题。"],
];

const experiments=[
  ["greenhouse","智慧温室控制","outdoors-greenhouse","在蔬菜育苗教学情景下操作四个控制。"],
  ["tractor","拖拉机模拟驾驶","old-tractor","低速试驾，前进和倒车，停车后检查后挂农具。"],
  ["drone","农业无人机巡田","drone","按起飞、航线、标记、返航落地的顺序完成。"],
  ["life","农作物全生命周期","rice","比较四种作物，按顺序操作七个生长阶段。"],
  ["water","智慧农田灌溉","irrigation","选择受水分区并为支路分配模拟流量。"],
  ["processing","农产品加工及包装","belt","按顺序完成清洗、分拣、称重、包装、运输、入库。"],
  ["energy","乡村新能源配置","solar","配置发电、储能和用电需求，比较模拟功率。"],
  ["river","河道生态治理","sluice","选择缓冲带和闸门开度，比较治理前后模拟指标。"],
  ["trade","乡村产业经营","scale","给种植、加工、运输与销售设定模拟参数。"],
  ["plan","美丽乡村规划","plan","在 5×5 教学沙盘上放置资产并检查道路连通。"],
];

export function mountRuralPractice(body, data, hooks, progress, save) {
  let release;
  const items=new Map(data.exhibits.map(row=>[row.id,row]));
  const el=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text});
  function button(text,run){
    const result=el("button",text);
    result.type="button";
    result.addEventListener("click",run);
    return result;
  }
  function overlook(id){
    const item=items.get(id);
    if(item)hooks.focus(item.view,item.position);
  }
  function play(id,frame) {
    if(!hooks.motion.selectById("base-scene",id,"",true))return;
    if(frame===undefined)hooks.motion.start(false);
    else hooks.motion.seek(frame);
  }
  function cleanup(){
    release?.();
    release=null;
    hooks.motion.endTask();
    hooks.growLight(false);
  }
  function menu() {
    cleanup();
    body.replaceChildren(el("p",`本机已完成 ${Object.keys(progress).length} / 10 项。`));
    for(const item of experiments) body.append(button(item[1]+(progress[item[0]] ? " · 已完成" : ""),()=>open(item)));
  }
  function open(item){
    cleanup();
    const [id,title,asset,goal]=item;
    overlook(asset);
    const out=el("p","");
    out.setAttribute("role","status");
    const exercise=el("div","");
    const report=message=>{out.textContent=message};
    const finish=message=>{hooks.motion.endTask(true);save(id);report(message+" 已保存本机学习记录。")};
    body.replaceChildren(el("h3",title),el("p",goal),
      button("返回实践清单",menu),button("重置实验",()=>open(item)),exercise,out);
    function select(label,options,onChange=()=>{}){
      const wrap=el("label",label+" ");
      const pick=el("select","");
      pick.setAttribute("aria-label",label);
      for(const [title,value] of options)pick.append(new Option(title,value));
      pick.onchange=()=>onChange(pick.value);
      wrap.append(pick);
      exercise.append(wrap);
      return pick;
    }
    function number(label,value,min,max){
      const input=el("input","");
      Object.assign(input,{type:"number",value,min,max});
      const wrap=el("label",label+" ");
      input.setAttribute("aria-label",label);
      wrap.append(input);
      exercise.append(wrap);
      return input;
    }
    function valid(...inputs) {
      return inputs.every(input=>input.value!==""&&input.checkValidity());
    }
    function toggle(label,run) {
      let enabled=false;
      const control=button(label+"：关",()=>{
        enabled=!enabled;
        control.textContent=label+"："+(enabled?"开":"关");
        control.setAttribute("aria-pressed",String(enabled));
        run(enabled);
      });
      control.setAttribute("aria-pressed","false");
      exercise.append(control);
      return control;
    }
    if(id==="greenhouse"){
      const t=number("目标温度 ℃",26,22,28),h=number("目标湿度 %",69,60,78);
      const state={fan:false,shade:false,drip:false,light:false};
      const simulation=el("p","");
      const meters=()=>{
        const temp=32-(state.fan?3:0)-(state.shade?3:0)+(state.light?1:0);
        const humid=57+(state.drip?12:0)-(state.fan?1:0);
        simulation.textContent=`模拟状态 ${temp} ℃ · ${humid}% · ${state.shade&&!state.light ? 7 : 14} klx`;
        return [temp,humid];
      };
      const operations=[
        ["通风","fan","rv_fan"],["遮阳帘","shade","rv_shade"],["滴灌","drip","rv_drip"],["补光","light",null],
      ];
      for(const [label,key,clip] of operations)toggle(label,on=>{
        state[key]=on;
        if(clip)play(clip,on ? undefined : 0);
        else hooks.growLight(on);
        meters();
      });
      exercise.append(el("p","范围仅适用于此合成育苗练习，传感器读数为模拟值。"),simulation,
        button("评估环境",()=>{
          const [temperature,humidity]=meters();
          if(!valid(t,h) || Math.abs(temperature-Number(t.value))>2 || Math.abs(humidity-Number(h.value))>4 ||
             !Object.values(state).every(Boolean)){
            report("环境及控制状态尚未达到设定目标，请调整四项开关。");
          } else finish("温度、湿度及补光状态符合本练习。");
        }));
      meters();
      return;
    }
    if(id==="tractor"){
      const driving=hooks.tractorInput();
      if(!driving){report("当前模型缺少驾驶组。");return}
      release=()=>driving.close();
      const speed=select("速度档",[["低速","1"],["中速","1.7"],["快速","2.4"]]);
      let forward=0, backward=0, turned=false, stopped=true, elevated=false;
      const advance=sign=>{
        const state=driving.drive(sign*Number(speed.value));
        if(state.blocked){report("已到道路边缘或前方受阻。减速或回正后再试。");return}
        if(sign>0)forward+=Number(speed.value);else backward+=Number(speed.value);
        stopped=false;
        report(`累计轮迹 ${state.distance.toFixed(1)} 米。`);
      };
      exercise.append(button("驾驶视角",()=>report(driving.view()?"已切换驾驶视角。":"已切换观察视角。")),
        button("前进",()=>advance(1)),button("倒车",()=>advance(-1)),
        button("左转",()=>{driving.turn(.17);turned=true;report("车身向左转。")}),
        button("右转",()=>{driving.turn(-.17);turned=true;report("车身向右转。")}),
        button("停车",()=>{stopped=true;report("车辆已停车。")}),
        button("切换农具高度",()=>{
          if(!stopped){report("请先停车再操作农具。");return}
          elevated=driving.tiller();
          report(elevated?"旋耕器已升起。":"旋耕器已放下。");
        }),button("完成驾驶",()=>{
          if(forward>=3 && backward>=1 && stopped && turned && elevated)finish("试驾及停车检查通过。");
          else report("需要前进至少 3 米、倒车至少 1 米、转向并停车升起农具。");
        }));
      return;
    }
    if(id==="drone"){
      const path=select("教学航线",[["西侧田块","west"],["主渠外缘","canal"]]);
      let airborne=false,done=false,marked=false;
      exercise.append(button("起飞",()=>{airborne=true;play("rv_drone_lift",2.5);report("已起飞并悬停。")}),
        button("巡检航线",()=>{
          if(!airborne){report("请先起飞。");return}
          done=true;
          play("rv_drone_patrol",path.value==="west"?1.85:2.35);
          report("已观察"+path.selectedOptions[0].textContent+"的教学检查点。");
        }),button("标记观测区",()=>{
          if(!done){report("尚未到达检查点。");return}
          marked=true;
          report("已暂存巡检标记："+path.selectedOptions[0].textContent+"。");
        }),button("返航落地",()=>{
          if(!marked){report("尚未记录观测区。");return}
          play("rv_drone_lift",4);
          airborne=false;
          finish("已完成固定航线巡田。");
        }));
      return;
    }
    if(id==="life"){
      let step=0;
      const crop=select("作物",[["水稻","rice"],["小麦","wheat"],["玉米","maize"],["叶菜","leafy"]],key=>{
        step=0;
        overlook(key);
        play("rv_"+key+"_growth",0);
        report("已切换作物。请从土地准备开始。");
      });
      const labels=["土地准备","播种","发芽","幼苗","生长","成熟","收割"];
      exercise.append(...labels.map((name,i)=>button(name,()=>{
        if(step!==i){report("请按阶段顺序操作，当前应选择"+labels[step]+"。");return}
        play("rv_"+crop.value+"_growth",[0,.18,.65,1.4,2.75,4,.09][i]);
        step++;
        if(step===labels.length)finish("已观察从播种到收割的教学阶段。");
        else report("已完成："+name+"。");
      })));
      return;
    }
    if(id==="water"){
      const left=select("西支渠",[["关闭","0"],["中流量","1"],["高流量","2"]]);
      const right=select("东支渠",[["关闭","0"],["中流量","1"],["高流量","2"]]);
      let opened=false;
      toggle("主水闸",on=>{opened=on;play("rv_sluice",on?4:0)});
      exercise.append(button("启动供水",()=>{
        if(!opened || Number(left.value)+Number(right.value)!==2 || left.value!==right.value){
          report("本练习要求主闸开启，两块田均使用中流量。");return;
        }
        play("rv_irrigation");
        finish("支渠分水均衡。");
      }));
      return;
    }
    if(id==="processing"){
      const stages=[["清洗","washer"],["分拣","sorter","rv_sort"],["称重","scale"],["包装","pack","rv_pack"],
                    ["运输","belt","rv_belt"],["入库","storage"]];
      let completed=0;
      for (const [i,[name,node,clip]] of stages.entries()) exercise.append(button(name,()=>{
        if(completed!==i){report("工序次序有误，请先完成"+stages[completed]?.[0]+"。");return}
        overlook(node);
        if(clip)play(clip);
        completed++;
        if(completed===stages.length)finish("货筐已按正确流程入库。");
        else report("已完成："+name+"。");
      }));
      return;
    }
    if(id==="energy"){
      const pv=number("光伏模拟功率 kW",4,0,10),wind=number("风能模拟功率 kW",3,0,10),
        battery=number("储能调用 kW",1,0,4),demand=number("用电需求 kW",8,1,24);
      exercise.append(button("调节光伏倾角",()=>play("rv_solar",3.5)),button("观察风机",()=>{overlook("wind");play("rv_wind")}),
        button("切换模拟夜景",()=>{const night=exercise.dataset.night!=="1";exercise.dataset.night=night?"1":"0";hooks.lighting(night)}),
        button("比较供需方案",()=>{
          if(!valid(pv,wind,battery,demand)){report("请输入模拟范围内的非负数。");return}
          const balance=Number(pv.value)+Number(wind.value)+Number(battery.value)-Number(demand.value);
          if(balance<0 || Number(pv.value)+Number(wind.value)===0)report(`模拟缺口 ${Math.max(0,-balance)} kW。请调整能源配置。`);
          else finish(`模拟备用功率 ${balance} kW，已满足用电需求。`);
        }));
      release=()=>hooks.lighting(false);
      return;
    }
    if(id==="river"){
      const scheme=select("治理方案",[["保持原状","base"],["增加湿地缓冲带","wetland"]]);
      const height=select("水闸开度",[["关闭","0"],["半开","0.5"],["全开","1"]],
                          value=>play("rv_sluice",Number(value)*4));
      exercise.append(button("观察水流",()=>{overlook("waterway");play("rv_water")}),button("查看模拟水质",()=>{
        const ratio=Number(height.value);
        const score=scheme.value==="wetland"?71+10*ratio:54+12*ratio;
        const level=(1.28-.42*ratio).toFixed(2);
        const result=`模拟水质指数 ${score.toFixed(0)}/100，教学水位 ${level} 米。`;
        if(scheme.value!=="wetland" || ratio!==.5)report(result+" 本练习要求湿地缓冲与中等开度。");
        else finish(result);
      }));
      return;
    }
    if(id==="trade"){
      const variety=select("经营品种",[["叶菜","0"],["水稻","1"],["玉米","2"]]);
      const cost=number("种植投入（模拟元）",200,0,5000),
        processing=number("加工成本（模拟元）",90,0,5000),
        transport=number("运输成本（模拟元）",60,0,5000),
        sale=number("销售收入（模拟元）",420,0,10000);
      exercise.append(button("核算模拟净收益",()=>{
        if(!valid(cost,processing,transport,sale)){report("请输入有效的模拟收支。");return}
        const reserve=[25,40,35][Number(variety.value)];
        const result=Number(sale.value)-Number(cost.value)-Number(processing.value)-Number(transport.value)-reserve;
        if(result<0)report(`当前方案为模拟亏损 ${-result} 元，可修改方案。`);
        else finish(`模拟净收益 ${result} 元，已计入种植风险预留 ${reserve} 元。`);
      }));
      return;
    }
    const tools=[["道路","路"],["民居","居"],["公共服务","服"],["绿地","绿"],["农田","田"],["新能源","能"]];
    const pick=select("沙盘构件",tools.map(pair=>[pair[0],pair[1]]));
    const grid=el("div","");
    grid.className="rv-plan-grid";
    const cells=Array(25).fill("");
    cells[22]="门";
    const edits=[];
    const neighbors=i=>[i-5,i+5,i%5>0?i-1:-1,i%5<4?i+1:-1].filter(index=>index>=0&&index<25);
    const squares=cells.map((initial,i)=>button(initial || "·",()=>{
      if(cells[i]){report("该格已占用，请选择相邻空格或撤销最后一次操作。");return}
      cells[i]=pick.value;
      edits.push(i);
      squares[i].textContent=cells[i];
      report("已放置"+pick.selectedOptions[0].textContent+"。");
    }));
    squares.forEach((node,i)=>{node.setAttribute("aria-label",`第 ${Math.floor(i/5)+1} 行第 ${i%5+1} 列`);grid.append(node)});
    const savedLayout=progress.plan?.cells;
    if(Array.isArray(savedLayout) && savedLayout.length===cells.length){
      exercise.append(button("载入已存方案",()=>{
        cells.splice(0,cells.length,...savedLayout);
        edits.length=0;
        squares.forEach((node,i)=>{node.textContent=cells[i] || "·"});
        report("已载入本机保存的方案。");
      }));
    }
    exercise.append(grid,button("撤销",()=>{
      const i=edits.pop();
      if(i===undefined)return;
      cells[i]="";squares[i].textContent="·";
      report("已撤销最后一次放置。");
    }),button("检查道路连通并保存",()=>{
      const queue=[22],connected=new Set(queue);
      for(let i=0;i<queue.length;i++)for(const n of neighbors(queue[i])){
        if(cells[n]==="路"&&!connected.has(n)){connected.add(n);queue.push(n)}
      }
      if(!tools.every(([,value])=>cells.includes(value)) ||
          cells.some((value,i)=>value&&value!=="门"&&value!=="路"&&!neighbors(i).some(n=>connected.has(n)))){
        report("需要六类构件，且每项设施至少邻接一条连通入口的道路。");return;
      }
      save(id,{cells:[...cells]});
      report("连通检查通过。已保存本机学习记录。");
    }));
  }
  menu();
  return cleanup;
}
