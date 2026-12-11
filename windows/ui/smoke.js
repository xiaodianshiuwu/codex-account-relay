(async () => {
  const wait = async () => {
    while (document.querySelector("main").hasAttribute("aria-busy")) {
      await new Promise(r => setTimeout(r, 100));
    }
    if (document.querySelector("#notice.fail")) throw Error(document.querySelector("#notice").innerText);
  };
  await wait();
  for (const id of ["accounts","sessions","doctor","auto","settings","home"]) {
    document.querySelector('nav [data-op="'+id+'"]').click();
    await wait();
    if (!document.querySelector('nav [data-op="'+id+'"].active') || !document.querySelector('section').children.length) throw Error(id);
  }
  document.querySelector('header [data-op="add"]').click();
  if(!document.querySelector("dialog").open)throw Error("add");
  document.querySelector('[data-op="cancel"]').click();
  await window.smokeResult("ok");
})().catch(e=>window.smokeResult(String(e)));
