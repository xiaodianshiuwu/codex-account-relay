(async () => {
  const wait = async () => {
    while (document.querySelector("main").hasAttribute("aria-busy")) {
      await new Promise(r => setTimeout(r, 60));
    }
    if (document.querySelector("#notice.fail")) throw Error(document.querySelector("#notice").innerText);
  };
  const click = async id => {
    const element = document.querySelector('button[data-op="'+id+'"]');
    if (!element) throw Error("Missing action " + id);
    element.click();
    await wait();
  };
  const save = async selector => {
    document.querySelector(selector).requestSubmit();
    await wait();
  };
  await wait();
  if (!document.querySelector("section").innerText.includes("72%")) throw Error("current quota");
  for (const id of ["accounts","sessions","doctor","auto","settings","home"]) {
    await click(id);
    if (!document.querySelector('nav [data-op="'+id+'"].active') || !document.querySelector('section').children.length) throw Error(id);
  }
  await click("add");
  if(!document.querySelector("dialog").open||!$("dialog [name=device]"))throw Error("add");
  await click("cancel");
  await click("accounts");
  const canvas=document.createElement("canvas");
  canvas.width=canvas.height=16;
  await avatar(accounts[0],await new Promise(resolve=>canvas.toBlob(resolve)));
  if(!document.querySelector(".avatar img"))throw Error("avatar");
  await click("reset");
  if(document.querySelector(".avatar img"))throw Error("reset avatar");
  await click("label");
  document.querySelector("dialog input").value="Relay QA";
  await save("dialog form");
  if(!document.querySelector("footer").innerText.includes("Relay QA")) throw Error("rename");
  const switchButton = document.querySelector('button[data-op="switch"]');
  if (!switchButton.closest("article").innerText.includes("0%") || switchButton.disabled) throw Error("empty quota");
  await click("switch");
  if(!document.querySelector("dialog select")) throw Error("thread picker");
  if(document.querySelector("dialog [name=idle]")) throw Error("unexpected activity gate");
  await click("cancel");
  await click("sessions");
  const query=document.querySelector("#query");
  query.value="Desktop integration";
  query.dispatchEvent(new Event("input",{bubbles:true}));
  if(document.querySelectorAll("#results button").length!==1) throw Error("search");
  await click("inspect");
  if(!document.querySelector("dialog").innerText.includes("30000")) throw Error("compressed session: "+document.querySelector("dialog").innerText);
  await click("cancel");
  await click("guard");
  document.querySelector('[name="continuation"]').value="继续测试";
  await save("#guard-settings");
  await click("reload");
  if(document.querySelector('[name="continuation"]').value!=="继续测试")throw Error("guard settings");
  await click("auto");
  document.querySelector('[name="thread"]').selectedIndex=1;
  document.querySelector('[name="prompt"]').value="继续当前任务";
  document.querySelector('[name="interval"]').value="7.5";
  await save("#auto");
  const persisted=await call("boot");
  if(persisted.auto.prompt!=="继续当前任务"||!persisted.auto.thread_id)throw Error("continuation settings");
  for (const alias of ["Personal","Studio"]) {
   const switched=await call("switch",{alias,desktop:false,confirmed:true,thread:""});
   if(!switched.changed || switched.to.alias!==alias)throw Error("direct CLI switch");
  }
  if(window.updateTray) {
   window.trayAction("switch",accounts[1].id);await wait();
   if(!$("dialog").open||!$("dialog textarea"))throw Error("tray switch");
   await click("cancel");
  }
  await click("settings");
  document.querySelector('[name="lang"]').value="en";
  document.querySelector('[name="theme"]').value="dark";
  await save("#prefs");
  if(document.documentElement.dataset.theme!=="dark"||document.querySelector("h1").innerText!=="Settings")throw Error("preferences");
  await window.smokeResult("ok");
})().catch(e=>window.smokeResult(String(e)));
