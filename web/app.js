(() => {
  const pages = ["overview","scanner","explorer","replay","research","settings"];
  const labels = {overview:"Overview",scanner:"Pattern scanner",explorer:"Pattern explorer",replay:"Replay lab",research:"Research lab",settings:"Connection details"};
  const navButtons = [...document.querySelectorAll("[data-page]")];
  function showPage(name) {
    if (!pages.includes(name)) name = "overview";
    document.querySelectorAll(".page").forEach(node => node.classList.toggle("active", node.id === "page-" + name));
    navButtons.forEach(button => button.classList.toggle("active", button.dataset.page === name));
    document.getElementById("breadcrumb-current").textContent = labels[name];
    if (location.hash !== "#" + name) history.replaceState(null, "", "#" + name);
    window.scrollTo({top:0,behavior:"smooth"});
  }
  navButtons.forEach(button => button.addEventListener("click", () => showPage(button.dataset.page)));
  window.addEventListener("hashchange", () => showPage(location.hash.slice(1)));
  showPage(location.hash.slice(1) || "overview");

  const familyButtons = [...document.querySelectorAll("[data-family]")];
  familyButtons.forEach(button => button.addEventListener("click", () => {
    familyButtons.forEach(item => item.classList.toggle("selected", item === button));
    const family = button.dataset.family;
    document.getElementById("scanner-count").textContent = family === "all" ? "0 RECORDS" : "0 " + family.toUpperCase() + " RECORDS";
  }));
  const instrument = document.getElementById("instrument-filter");
  const timeframe = document.getElementById("timeframe-filter");
  const state = document.getElementById("state-filter");
  [instrument,timeframe,state].forEach(control => control.addEventListener("input", () => {
    // Filters are ready for real detection records; never manufacture rows while the CORE bridge is absent.
    document.getElementById("scanner-count").textContent = "0 RECORDS";
  }));

  // PWA installation is offered only when the browser supplies a valid install prompt.
  let installPrompt = null;
  const installButton = document.getElementById("install-button");
  window.addEventListener("beforeinstallprompt", event => {
    event.preventDefault(); installPrompt = event; installButton.hidden = false;
  });
  installButton.addEventListener("click", async () => {
    if (!installPrompt) return;
    installPrompt.prompt();
    await installPrompt.userChoice;
    installPrompt = null; installButton.hidden = true;
  });

  if ("serviceWorker" in navigator && location.protocol.startsWith("http")) {
    window.addEventListener("load", () => navigator.serviceWorker.register("./sw.js").catch(() => {}));
  }
})();