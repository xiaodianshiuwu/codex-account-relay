"use strict";
const $ = s => document.querySelector(s);
const esc = v => String(v ?? "—").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const pending = new Map();
let seq=0, busy=false, page="home", accounts=[], threads=[], status={}, report, settings, version, dict={}, query="", prefs={lang:"zh-Hans",quota:"remaining",theme:"system"};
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
    pending.set(id,{resolve,reject});
    window.relayNative("__WINDOW_KEY__",id,{op,lang:prefs.lang,...data}).catch(e=>{pending.delete(id);reject(e)});
  });
}
function notice(msg="",error=false){
  $("#notice").textContent=msg;
  $("#notice").className=error?"fail":"";
}
const pages={
 home:["概览","M3 3h7v8H3z M14 3h7v5h-7z M3 15h7v6H3z M14 12h7v9h-7z"],
 accounts:["账号","M16 21v-2a6 6 0 0 0-12 0v2 M14 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M18 4q5 3 0 6 M18 14q4 1 4 6"],
 sessions:["会话","M5 4h14q2 0 2 2v10q0 2-2 2H9l-6 4V6q0-2 2-2 M8 9h8 M8 13h5"],
 auto:["自动接力","M3 9a9 9 0 0 1 16-3l2 3h-5 M21 15a9 9 0 0 1-16 3l-2-3h5"],
 doctor:["诊断","M2 12h5l3-9 4 18 3-9h5"],
 settings:["设置","M3 6h4m5 0h9M3 18h9m5 0h4 M12 6a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M17 18a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0"]
};
const button=(op,key,primary=false,i="")=>`<button type="button" data-op="${op}" data-i="${i}" class="${primary?"primary":""}">${t(key)}</button>`;
const name=a=>a.display_name || a.name || a.alias;
const current=()=>accounts.find(a=>a.active);
const identity=a=>`<div class="identity"><span class="avatar">${esc(Array.from(name(a))[0].toUpperCase())}</span><div><h2>${esc(name(a))}</h2><small>${esc(a.email)} · ${esc(a.plan?.toUpperCase())}</small></div></div>`;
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
 const list=recent?threads.slice(0,6):threads.filter(s=>[s.title,s.id,s.cwd,s.creator_alias].join(" ").toLowerCase().includes(query.toLowerCase()));
 return list.map(s=>`<button class="item" data-op="inspect" data-i="${esc(s.id)}"><span class="symbol">↗</span><span><strong class="cut">${esc(s.title||s.id)}</strong><small class="cut">${esc(s.creator_alias)} · ${esc(s.cwd)}</small></span><small>${when(s.updated_at)}</small></button>`).join("")||`<p>${t("暂无会话")}</p>`;
}
function home(){
 const a=current();
 return `<article class="hero row"><div>${a?identity(a):`<h2>${t(status.auth_present?"当前账号尚未纳入仓库":"未登录 Codex")}</h2>`}${a?.last_error?`<p class="warn">${esc(a.last_error)}</p>`:""}</div><div class="action">${button("accounts","账号")}${!a&&status.auth_present?button("capture","捕获当前账号",true):button("sync","刷新用量",true)}</div></article>
 <div class="duo">${quota(a,"primary")}${quota(a,"secondary")}</div>
 <article><div class="row head"><h2>${t("最近会话")}</h2>${button("sessions","查看全部")}</div>${sessions(true)}</article>`;
}
function accountList(){
 return `<div class="action">${button("capture","捕获当前账号")}${button("sync","刷新用量")}</div>`+accounts.map((a,i)=>`<article class="stack"><div class="row">${identity(a)}${a.active?`<span class="pill">${t("当前账号")}</span>`:""}</div>
 <div class="duo">${quota(a,"primary",true)}${quota(a,"secondary",true)}</div>
 ${a.last_error?`<p class="warn">${esc(a.last_error)}</p>`:""}
 <div class="row"><small>${esc(a.alias)} · ${t(prefs.quota==="remaining"?"剩余":"已用")}</small><div class="action">${button("label","重命名",false,i)}${a.active?"":button("switch","切换账号",true,i)}</div></div></article>`).join("") || "";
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
 ${threadPicker(settings.thread_id)}${submit("保存设置")}</form></article>`;
}
function preferences(){
 return `<article><form id="prefs">${select("lang","界面语言",[["zh-Hans","简体中文"],["zh-Hant","繁體中文"],["en","English"],["ja","日本語"]],prefs.lang)}
 ${select("theme","外观",[["system",t("跟随系统")],["light",t("亮色")],["dark",t("暗色")]],prefs.theme)}
 ${select("quota","额度显示",[["remaining",t("剩余额度")],["used",t("已使用")]],prefs.quota)}${submit("保存设置")}</form></article>
 <article class="stack"><h2>Codex Relay · Windows x64 · ${esc(version)}</h2><p>CODEX_HOME<br>${esc(status.codex_home)}</p><p>Relay<br>${esc(status.relay_home)}</p></article>`;
}
function doctor(){
 return button("diagnose","开始诊断",true)+(report?`<article>${report.checks.slice().sort((a,b)=>a.level.localeCompare(b.level)).map(c=>`<div class="row item"><div><b>${esc(c.check)}</b><p>${esc(c.message)}</p></div><span class="pill ${esc(c.level)}">${t(({pass:"通过",warn:"警告",fail:"失败"})[c.level])}</span></div>`).join("")}</article>`:"");
}
const dark=matchMedia("(prefers-color-scheme:dark)");
function appearance(){document.documentElement.dataset.theme=prefs.theme==="system"?(dark.matches?"dark":"light"):prefs.theme}
dark.addEventListener("change",appearance);
function render(){
 appearance(); document.documentElement.lang=prefs.lang;
 $("nav").innerHTML=Object.entries(pages).map(([id,[k,d]])=>`<button data-op="${id}" title="${t(k)}" class="${id===page?"active":""}"><svg viewBox="0 0 24 24"><path d="${d}"/></svg>${t(k)}</button>`).join("");
 $("footer").innerHTML=`<small>${t("当前账号")}</small><strong>${esc(current()?name(current()):"—")}</strong><small>v${esc(version)}</small>`;
 $("header").innerHTML=`<div><h1>${t(pages[page][0])}</h1><p>${t(status.desktop_running?"Codex 运行中":"Codex 未运行")}</p></div><div class="action">${button("reload","刷新")}${button("add","添加账号",true)}</div>`;
 $("section").innerHTML=({home,accounts:accountList,auto:autoForm,settings:preferences,doctor,sessions:()=>`<input id="query" placeholder="${t("搜索标题、目录、ID")}" value="${esc(query)}"><article id="results">${sessions()}</article>`})[page]();
}
function dialog(op,i,title,body,key){
 const f=$("dialog form");
 f.dataset.op=op; f.dataset.i=i;
 f.innerHTML=`<h2>${esc(title)}</h2>${body}<div class="action">${button("cancel","取消")}${submit(key)}</div>`;
 $("dialog").showModal();
}
async function reload(refresh=false){
 const results=await Promise.allSettled([call("list",{refresh}),call("sessions"),call("status")]);
 if(results[0].value)accounts=results[0].value.profiles;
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
document.addEventListener("input",e=>{if(e.target.name==="desktop")$("dialog select").disabled=!e.target.checked; if(e.target.id==="query"){query=e.target.value;$("#results").innerHTML=sessions()}});
document.addEventListener("click",e=>{
 const btn=e.target.closest("[data-op]:is(button)"); if(!btn)return;
 const {op,i}=btn.dataset;
 if(op==="cancel")return $("dialog").close();
 run(async()=>{
  if(Object.hasOwn(pages,op)){page=op;render();$("main").scrollTop=0;return}
  if(op==="sync"||op==="reload")return reload(op==="sync");
  if(op==="diagnose"){report=await call("doctor");render();return}
  if(op==="add"||op==="capture"||op==="label"){
   const rename=op==="label";
   dialog(op,i,btn.textContent,`<label>${t(rename?"重命名":"账号别名")}<input name="value" ${rename?"required":""} value="${rename?esc(name(accounts[i])):""}"></label>`,btn.textContent);return
  }
  if(op==="inspect"){
   const s=threads.find(s=>s.id===i);
   let m;
   try{const r=await call("inspect",{thread:i});m=r.metrics||{reason:r.reason}}catch(e){m={reason:e.message}}
   dialog("open",i,s.title||i,`<p>${esc(s.cwd)}<br>${esc(s.model)} · ${esc(s.reasoning_effort)}<br>${esc(i)}</p>
    <b>${t("累计 Token")} · ${esc(s.tokens_used)}</b><small>${esc(m.reason||m.size_human)} · ${t("缓存 Token")} ${esc(m.totals?.cached_input_tokens)}</small>`,"在 ChatGPT 中打开会话");return
  }
  if(op==="switch"){
   const a=accounts[i],activity=await call("activity");
   dialog(op,i,t("切换账号")+" · "+name(a),`<p>${esc(a.email)}</p>${threadPicker("")}
    ${check("desktop","重启并恢复",true)}
    <p>${t("Windows 切换说明")}</p>${activity.idle?"":`<p class="warn">${t("其他聊天仍在运行或状态待核实，请查看检测详情。")}</p>${check("idle","我确认没有正在进行的聊天，仅跳过活动轮次检测")}`}`,"切换账号");
  }
 });
});
document.addEventListener("submit",e=>{
 e.preventDefault();
 const f=e.target, d=new FormData(f), i=f.dataset.i,op=f.id||f.dataset.op;
 run(async()=>{
  if(op==="prefs"){prefs=await call("prefs",Object.fromEntries(d));render();return}
  if(op==="auto"){
   settings=await call("settings",{enabled:d.has("enabled"),allow_chatgpt_restart:d.has("allow"),thread:d.get("thread"),strategy:d.get("strategy"),remaining_threshold:Number(d.get("remaining")),interval:Number(d.get("interval"))});
   schedule();render();return t("已保存")
  }
  $("dialog").close();
  const value=d.get("value")?.trim();
  const result=await call(op,{confirmed:true,desktop:d.has("desktop"),idle:d.has("idle"),alias:accounts[i]?.alias||value,name:value,thread:op==="open"?i:(d.has("desktop")?d.get("thread"):"")});
  await reload();return result.changed===false?t("目标账号已经是当前账号"):t("操作完成");
 });
});
let timer;
function schedule(){
 clearTimeout(timer);
 if(!settings.enabled||!settings.allow_chatgpt_restart)return;
 const deadline=Date.now()+settings.interval*1000;
 const tick=async()=>{
  if(Date.now()<deadline||busy||$("dialog").open){timer=setTimeout(tick,Math.min(2147483647,Math.max(500,deadline-Date.now())));return}
  await run(async()=>{
   const r=await call("auto");
   if(r.action==="switched"){await reload();return t("操作完成")}
   if(r.action==="blocked"||r.reason?.startsWith("no-"))throw Error(r.continue_error||r.reason);
  });
  schedule();
 };
 timer=setTimeout(tick,Math.min(2147483647,settings.interval*1000));
}
run(async()=>{
 const boot=await call("boot");dict=boot.dict;settings=boot.auto;version=boot.version;
 Object.assign(prefs,boot.prefs);render();schedule();await reload();
});
