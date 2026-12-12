"use strict";
const $ = s => document.querySelector(s);
const esc = v => String(v ?? "—").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const pending = new Map();
let loginID=0,seq=0, busy=false, page="home", accounts=[], threads=[], status={}, report, settings, version, dict={}, query="", prefs={lang:"zh-Hans",quota:"remaining",theme:"system"};
const t = k => dict[prefs.lang]?.[k] || k;
window.receiveRelay = (id,result) => {
  const job=pending.get(id);
  if(!job)return;
  pending.delete(id);
  result.error ? job.reject(Error(result.error)) : job.resolve(result.value);
};
function call(op, data={}){
  return new Promise((resolve,reject)=>{
    const id=++seq;
    if(op==="add")loginID=id;
    pending.set(id,{resolve,reject});
    window.relayNative("__WINDOW_KEY__",id,{op,lang:prefs.lang,...data}).catch(e=>{pending.delete(id);reject(e)});
  });
}
window.loginLine=(id,line)=>{
 if(id===loginID&&$("#login-log"))$("#login-log").textContent+=line.replace(/\x1b\[[0-9;]*m/g,"");
};
function notice(msg="",error=false){
  $("#notice").textContent=msg;
  $("#notice").className=error?"fail":"";
}
let guardData, host="", guardQuery="", creator="";
const pages={
 home:["概览","M3 3h7v8H3z M14 3h7v5h-7z M3 15h7v6H3z M14 12h7v9h-7z"],
 accounts:["账号","M16 21v-2a6 6 0 0 0-12 0v2 M14 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M18 4q5 3 0 6 M18 14q4 1 4 6"],
 sessions:["会话","M5 4h14q2 0 2 2v10q0 2-2 2H9l-6 4V6q0-2 2-2 M8 9h8 M8 13h5"],
 auto:["自动接力","M3 9a9 9 0 0 1 16-3l2 3h-5 M21 15a9 9 0 0 1-16 3l-2-3h5"],
 guard:["额度守护","M12 2 3 6v6q0 6 9 10 9-4 9-10V6z M8 12l3 3 5-6"],
 doctor:["诊断","M2 12h5l3-9 4 18 3-9h5"],
 settings:["设置","M3 6h4m5 0h9M3 18h9m5 0h4 M12 6a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M17 18a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0"]
};
const button=(op,key,primary=false,i="")=>`<button type="button" data-op="${op}" data-i="${i}" class="${primary?"primary":""}">${t(key)}</button>`;
const name=a=>a.display_name || a.name || a.alias;
const current=()=>accounts.find(a=>a.active);
const identity=a=>`<div class="identity"><span class="avatar">${a.avatar?`<img src="data:image/png;base64,${esc(a.avatar)}" alt="">`:esc(Array.from(name(a))[0].toUpperCase())}</span><div><h2>${esc(name(a))}</h2><small>${esc(a.email)} · ${esc(a.plan?.toUpperCase())}</small></div></div>`;
const when=n=>n?new Date(n>1e11?n:n*1000).toLocaleString(prefs.lang,{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"}):"—";
function quota(a,key,small=false){
 const w=a?.usage?.[key], used=w?.used_percent, known=Number.isFinite(used)&&used>=0&&used<=100&&(!w.resets_at||w.resets_at>Date.now()/1000);
 const shown=known?(prefs.quota==="remaining"?100-used:used):0, val=known?Number(shown.toFixed(1))+"%":"—";
 const ink=used>=95?"var(--red)":used>=80?"var(--gold)":key==="primary"?"var(--accent)":"var(--green)";
 const title=t(key==="primary"?"5 小时额度":"每周额度");
 if(small)return `<div><div class="row"><small>${title}</small><b>${val}</b></div><div class="track"><i style="width:${shown}%;background:${ink}"></i></div></div>`;
 return `<article class="quota"><div class="dial" style="--ink:${ink};--val:${shown}%"><b>${val}</b></div><div><small>${t(prefs.quota==="remaining"?"剩余额度":"已使用")}</small><h2>${title}</h2><small>${known?t("重置时间")+" "+when(w.resets_at):t("暂无数据")}</small></div></article>`;
}
function sessions(recent=false){
 const list=recent?threads.slice(0,6):threads.filter(s=>(!creator||s.creator_alias===creator)&&[s.title,s.id,s.cwd,s.creator_alias].join(" ").toLowerCase().includes(query.toLowerCase()));
 return list.map(s=>`<button class="item" data-op="inspect" data-i="${esc(s.id)}"><span class="symbol">↗</span><span><strong class="cut">${esc(s.title||s.id)}</strong><small class="cut">${esc(s.creator_alias)} · ${esc(s.cwd)}</small></span><small>${when(s.updated_at)}</small></button>`).join("")||`<p>${t("暂无会话")}</p>`;
}
function home(){
 const a=current();
 return `<article class="hero row"><div>${a?identity(a):`<h2>${t(status.auth_present?"当前账号尚未纳入仓库":"未登录 Codex")}</h2>`}${a?.last_error?`<p class="warn">${esc(a.last_error)}</p>`:""}</div><div class="action">${button("accounts","账号")}${a?button("restart","重启并恢复"):""}${!a&&status.auth_present?button("capture","捕获当前账号",true):button("sync","刷新用量",true)}</div></article>
 <div class="duo">${quota(a,"primary")}${quota(a,"secondary")}</div>
 <article><div class="row head"><h2>${t("最近会话")}</h2>${button("sessions","查看全部")}</div>${sessions(true)}</article>`;
}
function accountList(){
 return `<div class="action">${button("capture","捕获当前账号")}${button("sync","刷新用量")}</div>`+accounts.map((a,i)=>`<article class="stack"><div class="row">${identity(a)}${a.active?`<span class="pill">${t("当前账号")}</span>`:""}</div>
 <div class="duo">${quota(a,"primary",true)}${quota(a,"secondary",true)}</div>
 ${a.last_error?`<p class="warn">${esc(a.last_error)}</p>`:""}
 <div class="row"><small>${esc(a.alias)} · ${t(prefs.quota==="remaining"?"剩余":"已用")}</small><div class="action">${button("avatar","更换头像",false,i)}${a.avatar?button("reset","恢复默认头像",false,i):""}${button("label","重命名",false,i)}${a.active?button("restart","重启并恢复"):button("switch","切换账号",true,i)}</div></div></article>`).join("") || "";
}
const select=(key,label,items,chosen)=>`<label>${t(label)}<select name="${key}">${items.map(([v,l])=>`<option value="${esc(v)}" ${v===chosen?"selected":""}>${esc(l)}</option>`).join("")}</select></label>`;
const check=(key,label,on=false)=>`<label><input name="${key}" type="checkbox" ${on?"checked":""}>${t(label)}</label>`;
const threadPicker=id=>select("thread","会话",[["",t("仅切换账号")],...(id&&!threads.some(s=>s.id===id)?[[id,id]]:[]),...threads.map(s=>[s.id,s.title||s.id])],id);
const submit=k=>`<button class="primary">${t(k)}</button>`;
function autoForm(){
 return `<article><form id="auto"><p>${t("Windows 自动接力说明")}</p>
 ${check("enabled","启用自动接力",settings.enabled)}${check("allow","允许自动接力重启 ChatGPT",settings.allow_chatgpt_restart)}
 <div class="duo"><label>${t("剩余额度阈值")} (%)<input required name="remaining" type="number" min="0" max="100" step="any" value="${settings.remaining_threshold}"></label>
 <label>${t("检查间隔（秒）")}<input required name="interval" type="number" min="0" step="any" value="${settings.interval}"></label></div>
 ${select("strategy","切换策略",[["best",t("最佳额度")],["next",t("账号顺序")]],settings.strategy)}
 ${threadPicker(settings.thread_id)}
 <label>${t("续跑提示词")}<textarea name="prompt">${esc(settings.prompt)}</textarea></label>${submit("保存设置")}</form></article>`;
}
function preferences(){
 return `<article><form id="prefs">${select("lang","界面语言",[["zh-Hans","简体中文"],["zh-Hant","繁體中文"],["en","English"],["ja","日本語"]],prefs.lang)}
 ${select("theme","外观",[["system",t("跟随系统")],["light",t("亮色")],["dark",t("暗色")]],prefs.theme)}
 ${select("quota","额度显示",[["remaining",t("剩余额度")],["used",t("已使用")]],prefs.quota)}${select("numbers","数字格式",[["full",t("完整数值")],["compact",t("简写")]],prefs.numbers)}
 ${submit("保存设置")}</form></article>
 <div class="action">${button("folder","打开凭据仓库")}${button("docs","打开使用文档")}</div>
 <article class="stack"><h2>Codex Relay · Windows x64 · ${esc(version)}</h2><p>CODEX_HOME<br>${esc(status.codex_home)}</p><p>Relay<br>${esc(status.relay_home)}</p></article>`;
}
function guardList(){
 const rows=guardData.threads.map((s,i)=>{
  if((host&&s.hostId!==host)||![s.name,s.cwd,s.id].join(" ").toLowerCase().includes(guardQuery.toLowerCase()))return "";
  const running=guardData.monitors.some(m=>m.monitoring&&m.threadId===s.id&&m.hostId===s.hostId);
  return `<div class="row item"><div><b>${esc(s.name)}</b><small>${esc(s.hostName)} · ${esc(s.cwd)} · ${esc(s.id)}</small></div>${running?t("已连接"):button("guard-start","开始守护",true,i)}</div>`;
 }).join("");
 return rows||t("暂无可显示的聊天");
}
function guard(){
 if(!guardData)return "";
 const g=guardData.settings;
 const field=(k,title)=>`<label>${t(title)}<input type="number" name="${k}" required min="0" step="any" value="${g[k]}"></label>`;
 return `<div class="duo">${guardData.hosts.filter(h=>!host||h.id===host).map(h=>`<article><h2>${esc(h.id==="local"?t("本机"):h.name)}</h2>
 <small>${esc(h.reason||h.quotaReason||t(h.connected?"已连接":"未连接"))}</small>
 ${h.windows.map(w=>`<p>${w.windowDurationMins/60} h · ${t("剩余")} ${esc(w.remaining)}% · ${when(w.resetsAt)}</p>`).join("")}
 ${(h.forecast?.slots||[]).map(s=>`<small>${esc(t(s.label))} · ${when(s.start)}</small>`).join("")}</article>`).join("")}</div>
 ${guardData.warnings.map(w=>`<p class="warn">${esc(w)}</p>`).join("")}
 <article><form id="guard-settings"><div class="trio">${field("threshold","停止阈值（%）")}${field("resumeRemaining","恢复阈值（%）")}${field("interval","检查间隔（秒）")}</div>
 <label>${t("续跑提示词")}<textarea name="continuation" required>${esc(g.continuation)}</textarea></label>${submit("保存设置")}</form></article>
 <p>${t("开始后在后台运行，退出 Relay 也会继续；停止守护仅取消后续操作。周额度只显示；未知回执不会自动重发。")}</p>
 ${guardData.monitors.map((m,i)=>host&&m.hostId!==host?"":`<article class="row"><div><b>${esc(m.hostId)} · ${esc(m.displayPhase)}</b><p>${esc(m.threadId)} · ${esc(m.reason)}</p></div>${m.monitoring?button("guard-stop","停止守护",false,i):""}</article>`).join("")}
 <div class="duo">${select("host","主机",[["",t("所有主机")],...guardData.hosts.map(h=>[h.id,h.id==="local"?t("本机"):h.name])],host)}
 <label>${t("会话")}<input id="guard-query" value="${esc(guardQuery)}" placeholder="${t("搜索标题、目录、ID")}"></label></div>
 <article id="guard-list">${guardList()}</article>`;
}
async function avatar(account,file){
 let image="";
 if(file){
  const source=await createImageBitmap(file);
  const canvas=document.createElement("canvas");
  canvas.width=canvas.height=256;
  const side=Math.min(source.width,source.height);
  canvas.getContext("2d").drawImage(source,(source.width-side)/2,(source.height-side)/2,side,side,0,0,256,256);
  source.close();image=canvas.toDataURL("image/png").split(",")[1];
 }
 await call("avatar",{id:account.id,image});
 account.avatar=image;render();
}
function number(n){return prefs.numbers==="compact"&&Number.isFinite(n)?Intl.NumberFormat("en",{notation:"compact"}).format(n):esc(n)}
function doctor(){
 return button("diagnose","开始诊断",true)+(report?`<article>${report.checks.slice().sort((a,b)=>a.level.localeCompare(b.level)).map(c=>`<div class="row item"><div><b>${esc(c.check)}</b><p>${esc(c.message)}</p></div><span class="pill ${esc(c.level)}">${t(({pass:"通过",warn:"警告",fail:"失败"})[c.level])}</span></div>`).join("")}</article>`:"");
}
const dark=matchMedia("(prefers-color-scheme:dark)");
function appearance(){document.documentElement.dataset.theme=prefs.theme==="system"?(dark.matches?"dark":"light"):prefs.theme}
dark.addEventListener("change",appearance);
function render(){
 window.updateTray?.("__WINDOW_KEY__",[
  {label:t("打开 Codex Relay"),op:"show"},
  ...accounts.map(a=>({label:(a.active?"✓ ":"")+name(a)+" · "+(a.email||a.alias),op:a.active?"accounts":"switch",id:a.id})),
  {label:t("刷新账号用量"),op:"sync"},{label:t("打开最近会话"),op:"recent"},
  {label:t("额度守护"),op:"guard"},{label:t("外观"),op:"settings"},{label:t("退出 Codex Relay"),op:"exit"}]);
 appearance(); document.documentElement.lang=prefs.lang;
 $("nav").innerHTML=Object.entries(pages).map(([id,[k,d]])=>`<button data-op="${id}" title="${t(k)}" class="${id===page?"active":""}"><svg viewBox="0 0 24 24"><path d="${d}"/></svg>${t(k)}</button>`).join("");
 $("footer").innerHTML=`<small>${t("当前账号")}</small><strong>${esc(current()?name(current()):"—")}</strong><small>v${esc(version)}</small>`;
 $("header").innerHTML=`<div><h1>${t(pages[page][0])}</h1><p>${t(status.desktop_running?"Codex 运行中":"Codex 未运行")}</p></div><div class="action">${button("reload","刷新")}${button("add","添加账号",true)}</div>`;
 $("section").innerHTML=({home,guard,accounts:accountList,auto:autoForm,settings:preferences,doctor,sessions:()=>`<div class="duo"><label>${t("会话")}<input id="query" placeholder="${t("搜索标题、目录、ID")}" value="${esc(query)}"></label>${select("creator","创建者",[["",t("全部账号")],...accounts.map(a=>[a.alias,name(a)+" · "+a.alias])],creator)}</div><article id="results">${sessions()}</article>`})[page]();
}
function dialog(op,i,title,body,key){
 if($("dialog").open)$("dialog").close();
 const f=$("dialog form");
 f.dataset.op=op; f.dataset.i=i;
 f.innerHTML=`<h2>${esc(title)}</h2>${body}<div class="action">${button("cancel","取消")}${submit(key)}</div>`;
 $("dialog").showModal();
}
async function reload(refresh=false){
 if(page==="guard")guardData=await call("guard");
 const results=await Promise.allSettled([call("list",{refresh}),call("sessions"),call("status")]);
 if(results[0].value)accounts=results[0].value.profiles;
 if(!accounts.some(a=>a.alias===creator))creator="";
 if(results[1].value)threads=results[1].value.threads;
 if(results[2].value)status=results[2].value;
 render();
 const failed=results.find(r=>r.reason);
 if(failed)throw failed.reason;
}
async function run(fn){
 if(busy)return;
 busy=true;notice(t("处理中…"));document.querySelector("main").setAttribute("aria-busy","true");
 try{notice(await fn()||"")}catch(e){notice(e.message,true)}
 finally{busy=false;$("main").removeAttribute("aria-busy")}
}
window.trayAction=(op,id)=>{
 if($("dialog").open||busy)return;
 if(op==="switch"){
  const i=accounts.findIndex(a=>a.id===id);
  if(i<0||accounts[i].active)return;
  page="accounts";render();$(`[data-op="switch"][data-i="${i}"]`)?.click();
 }else if(op==="recent"){
  if(threads.length)dialog("open",threads[0].id,t("打开最近会话"),esc(threads[0].title),"打开最近会话");
 }else $(`[data-op="${op}"]`)?.click();
};
document.addEventListener("input",e=>{
 if(e.target.name==="desktop")for(const item of $("dialog").querySelectorAll("select,textarea,[name=idle]"))item.disabled=!e.target.checked;
 if(e.target.name==="creator"){creator=e.target.value;$("#results").innerHTML=sessions()}
 if(e.target.id==="query"){query=e.target.value;$("#results").innerHTML=sessions()}
 if(e.target.id==="guard-query"){guardQuery=e.target.value;$("#guard-list").innerHTML=guardList()}
 if(e.target.name==="host"){host=e.target.value;
  const form=$("#guard-settings"),values=new FormData(form);
  render();
  if(form.dataset.dirty){for(const [k,v] of values)$("#guard-settings").elements[k].value=v;$("#guard-settings").dataset.dirty="1"}}
});
document.addEventListener("click",e=>{
 const btn=e.target.closest("[data-op]:is(button)"); if(!btn)return;
 const {op,i}=btn.dataset;
 if(op==="copy"){
  const input=document.createElement("input");input.value=i;$("dialog").append(input);input.select();
  try{if(document.execCommand("copy"))btn.textContent=t("操作完成")}finally{input.remove()}
  return
 }
 if(op==="cancel-login"){window.cancelLogin?.("__WINDOW_KEY__",loginID);return}
 if(op==="cancel")return $("dialog").close();
 run(async()=>{
  if(op==="folder"||op==="docs"){await call(op,{confirmed:true});return}
  if(op==="avatar"){
   const file=document.createElement("input");file.type="file";file.accept="image/*";
   const a=accounts[i];file.onchange=()=>{if(file.files.length)run(()=>avatar(a,file.files[0]))};file.click();return
  }
  if(op==="reset")return avatar(accounts[i]);
  if(op==="guard-start"||op==="guard-stop"){
   const s=(op==="guard-start"?guardData.threads:guardData.monitors)[i];
   dialog(op,i,btn.textContent,`<p>${esc(s.hostName||s.hostId)} · ${esc(s.name||s.threadId)}</p><p>${esc(s.id||s.threadId)}</p>
   <p>${t("开始后在后台运行，退出 Relay 也会继续；停止守护仅取消后续操作。周额度只显示；未知回执不会自动重发。")}</p>`,btn.textContent);return
  }
  if(op==="restart"){$("dialog").close();dialog(op,i,btn.textContent,threadPicker(threads.some(s=>s.id===i)?i:threads[0]?.id||""),"我确认现在退出并重启 ChatGPT");return}
  if(Object.hasOwn(pages,op)){if(op==="auto")settings=(await call("boot")).auto;if(op==="guard")guardData=await call("guard");page=op;render();$("main").scrollTop=0;return}
  if(op==="sync"||op==="reload"){
   if(page==="auto")settings=(await call("boot")).auto;
   return reload(op==="sync");
  }
  if(op==="diagnose"){report=await call("doctor");render();return}
  if(op==="add"||op==="capture"||op==="label"){
   const rename=op==="label";
   dialog(op,i,btn.textContent,`<label>${t(rename?"重命名":"账号别名")}<input name="value" ${rename?"required":""} value="${rename?esc(name(accounts[i])):""}"></label>${op==="add"?check("device","使用设备码登录（浏览器不方便打开时）"):""}`,btn.textContent);return
  }
  if(op==="inspect"){
   const s=threads.find(s=>s.id===i);
   let m;
   try{const r=await call("inspect",{thread:i});m=r.metrics||{reason:r.reason}}catch(e){m={reason:e.message}}
   const owner=accounts.findIndex(a=>a.alias===s.creator_alias);
   const totals=m.totals||{};
   const fields=[["输入",totals.input_tokens],["输出",totals.output_tokens],["推理",totals.reasoning_output_tokens],["请求",totals.requests],["加密推理项",m.reasoning_encrypted_items],["推理项总数",m.reasoning_items],["压缩检查点",m.compactions?.length],["累计缓存命中率",totals.cache_ratio!=null?totals.cache_ratio+"%":null]];
   dialog("open",i,s.title||i,`<p>${esc(s.cwd)}<br>${esc(s.model)} · ${esc(s.reasoning_effort)}<br>${esc(i)}</p>
    <b>${t("累计 Token")} · ${number(s.tokens_used)}</b><small>${esc(m.reason||m.size_human)} · ${t("缓存 Token")} ${number(m.totals?.cached_input_tokens)}</small>
    <div class="action">${button("copy","复制 ID",false,esc(i))}${button("inspect","重新分析",false,esc(i))}
    ${owner>=0&&!accounts[owner].active?button("creator-switch","切换账号",false,owner):button("restart","重启并打开",false,esc(i))}</div>
    <div class="duo">${fields.map(([k,v])=>`<small>${t(k)} · ${number(v)}</small>`).join("")}</div>
    ${(m.turns||[]).map((r,n)=>`<details><summary>#${n+1} · ${t("请求")} ${number(r.requests)} · ${t("命中")} ${number(r.total_cache_ratio)}%</summary>
    <small>${t("首轮输入 Token")} ${number(r.first_input_tokens)} · ${t("首轮缓存命中率")} ${number(r.first_cache_ratio)}% · ${t("末轮缓存命中率")} ${number(r.last_cache_ratio)}%</small></details>`).join("")}`,"在 ChatGPT 中打开会话");return
  }
  if(op==="switch"||op==="creator-switch"){
   const selected=op==="creator-switch"?$("dialog form").dataset.i:"";
   $("dialog").close();
   const a=accounts[i],activity=await call("activity");
   dialog("switch",i,t("切换账号")+" · "+name(a),`<p>${esc(a.email)}</p>${threadPicker(selected)}
    ${check("desktop","重启并恢复",true)}
    <label>${t("切号后继续原聊天")}<textarea name="prompt" placeholder="${t("Windows 自动接力说明")}"></textarea></label>
    <p>${t("填写续跑提示词后会先中断所选轮次，再切号并发送提示词。")}</p>
    <p>${t("Windows 切换说明")}</p>${activity.idle?"":`<p class="warn">${t("其他聊天仍在运行或状态待核实，请查看检测详情。")}</p>${check("idle","我确认没有正在进行的聊天，仅跳过活动轮次检测")}`}`,"切换账号");
  }
 });
});
document.addEventListener("submit",e=>{
 e.preventDefault();
 const f=e.target, d=new FormData(f), i=f.dataset.i,op=f.id||f.dataset.op;
 run(async()=>{
  if(op==="guard-settings"){
   guardData.settings=await call(op,{settings:{threshold:Number(d.get("threshold")),resumeRemaining:Number(d.get("resumeRemaining")),interval:Number(d.get("interval")),continuation:d.get("continuation")}});
   render();return t("已保存")
  }
  if(op==="guard-start"||op==="guard-stop"){
   const s=(op==="guard-start"?guardData.threads:guardData.monitors)[i];
   $("dialog").close();await call(op,{host:s.hostId,thread:s.threadId||s.id,confirmed:true});
   guardData=await call("guard");render();return t("操作完成")
  }
  if(op==="prefs"){prefs=await call("prefs",Object.fromEntries(d));render();return}
  if(op==="auto"){
   settings=await call("settings",{prompt:d.get("prompt"),enabled:d.has("enabled"),allow_chatgpt_restart:d.has("allow"),thread:d.get("thread"),strategy:d.get("strategy"),remaining_threshold:Number(d.get("remaining")),interval:Number(d.get("interval"))});
   schedule();render();return t("已保存")
  }
  if(d.get("prompt")?.trim()&&!d.get("thread"))throw Error(t("请选择聊天"));
  $("dialog").close();
  const value=d.get("value")?.trim();
  if(op==="add")$("#notice").innerHTML=button("cancel-login","取消登录")+"<pre id='login-log'></pre>";
  const result=await call(op,{confirmed:true,device:d.has("device"),prompt:d.get("prompt")||"",desktop:d.has("desktop"),idle:d.has("idle"),alias:accounts[i]?.alias||value,name:value,thread:op==="open"?i:((d.has("desktop")||op==="restart")?d.get("thread"):"")});
  await reload();
  if(result.thread_resume_error)return t("账号已切换，未能确认原聊天已打开")+" · "+result.thread_resume_error;
  if(result.continue_error)throw Error(result.continue_error);
  return result.changed===false?t("目标账号已经是当前账号"):t("操作完成");
 });
});
setInterval(async()=>{
 if(busy||$("dialog").open||page!=="guard"||$("form:focus-within")||$("#guard-query:focus"))return;
 try{
  const data=await call("guard-status");
  if(page==="guard"&&!busy&&!$("dialog").open&&!$("form:focus-within")&&!$("#guard-query:focus")&&!$("#guard-settings").dataset.dirty&&JSON.stringify(guardData.monitors)!==JSON.stringify(data)){
   guardData.monitors=data;
   render()
  }
 }catch(e){notice(e.message,true)}
},5000);
document.addEventListener("input",e=>{if(e.target.form?.id==="guard-settings")e.target.form.dataset.dirty="1"});
function startSync(){
 let updating=false,lastFull=0;
 async function refresh(){
  if(busy||updating||$("dialog").open||!accounts.length)return;
  updating=true;
  const full=Date.now()-lastFull>=300000;
  try{
   if(full)lastFull=Date.now();
   const result=await (full?call("list",{refresh:true}):call("usage"));
   if(busy||$("dialog").open)return;
   const map=new Map(result.profiles.map(p=>[p.id,p]));
   for(const a of accounts){
    const fresh=map.get(a.id);
    if(fresh)for(const k of ["usage","last_error","last_verified_at","status"])a[k]=fresh[k]
   }
   if(page==="home"||page==="accounts")render();
  }catch(e){if(!busy)notice(e.message,true)}
  finally{updating=false}
 }
 setTimeout(refresh,100);
 setInterval(refresh,10000);
}
let timer;
function schedule(){
 clearTimeout(timer);
 if(!settings.enabled||!settings.allow_chatgpt_restart)return;
 const deadline=Date.now()+settings.interval*1000;
 const tick=async()=>{
  if(Date.now()<deadline||busy||$("dialog").open){timer=setTimeout(tick,Math.min(2147483647,Math.max(500,deadline-Date.now())));return}
  await run(async()=>{
   const r=await call("auto");
   if(r.action==="switched"){
    await reload();
    if(r.thread_resume_error)return t("账号已切换，未能确认原聊天已打开")+" · "+r.thread_resume_error;
    if(r.continue_error)throw Error(r.continue_error);
    return t("操作完成")
   }
   if(r.action==="blocked"||r.reason?.startsWith("no-"))throw Error(r.continue_error||r.reason);
  });
  schedule();
 };
 timer=setTimeout(tick,Math.min(2147483647,settings.interval*1000));
}
run(async()=>{
 const boot=await call("boot");dict=boot.dict;settings=boot.auto;version=boot.version;
 Object.assign(prefs,boot.prefs);render();schedule();await reload();
 if(!boot.testing)startSync();
});
