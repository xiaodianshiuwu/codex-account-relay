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
  if(!document.querySelector("dialog").open)throw Error("add");
  await click("cancel");
  await click("accounts");
  await click("label");
  document.querySelector("dialog input").value="Relay QA";
  await save("dialog form");
  if(!document.querySelector("footer").innerText.includes("Relay QA")) throw Error("rename");
  const switchButton = document.querySelector('button[data-op="switch"]');
  if (!switchButton.closest("article").innerText.includes("0%") || switchButton.disabled) throw Error("empty quota");
  await click("switch");
  if(!document.querySelector("dialog select")) throw Error("thread picker");
  await click("cancel");
  await click("sessions");
  const query=document.querySelector("#query");
  query.value="Desktop integration";
  query.dispatchEvent(new Event("input",{bubbles:true}));
  if(document.querySelectorAll("#results button").length!==1) throw Error("search");
  await click("inspect");
  if(!document.querySelector("dialog").innerText.includes("30000")) throw Error("compressed session: "+document.querySelector("dialog").innerText);
  await click("cancel");
  await click("auto");
  document.querySelector('[name="interval"]').value="7.5";
  await save("#auto");
  await click("settings");
  document.querySelector('[name="lang"]').value="en";
  document.querySelector('[name="theme"]').value="dark";
  await save("#prefs");
  if(document.documentElement.dataset.theme!=="dark"||document.querySelector("h1").innerText!=="Settings")throw Error("preferences");
  await window.smokeResult("ok");
})().catch(e=>window.smokeResult(String(e)));
