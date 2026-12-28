"use strict";
// Audit 11, PR 10: an address « #/… » is a page of the app, but the server cannot see what follows « # » and sends the home page:
// a student opening their list saw the home for a second, and for good when app.js could not load. This small file runs before
// the first paint: the home stays hidden behind « Chargement… » (style.css, html.arrive) until app.js draws the page asked for.
// sprint 4: a page the server wrote stays readable without app.js, but its buttons do nothing: said once above it.
// R.dataset.app is set by the last line of app.js: it came, could be read and ran
// (in a block: app.js is read in the same scope, and one name declared in both would stop the whole site)
{
  const R = document.documentElement, app = /^#\/./.test(location.hash);
  if (app) R.className = "arrive";
  let dit = false;
  const dire = () => {
    if (dit || (app ? R.className !== "arrive" : R.dataset.app)) return;
    dit = true;
    const v = document.getElementById("view"), p = document.createElement("p"), a = document.createElement("a");
    p.className = "card";
    p.id = "entree-dit";
    p.setAttribute("role", "alert");
    p.textContent = `Cette page n'a pas pu se charger${app ? "" : " en entier"}. Vérifiez votre connexion, puis rechargez-la. `;
    if (!app) {
      v.prepend(p);
      return;
    }
    a.href = "/";
    a.textContent = "Aller à l'accueil";
    p.appendChild(a);
    v.replaceChildren(p);
    R.className = "";
  };
  // app.js did not come, or came and could not run (an old browser), or never answers; one that arrives after 30 s still replaces the message
  addEventListener("error", (e) => {
    if (/\/static\/app\.js/.test((e.target && e.target.src) || e.filename || "")) dire();
  }, true);
  setTimeout(dire, 30000);
}
// 2026-12-27: the search page needs /api/carte before its list, 2 to 5 s on a server that has just started; app.js asked it about 3 s
// after the opening on a phone. Asked here, it is computed while app.js downloads (the same request as app.js's own: never twice)
if (/^#\/(carte|recherche|s)(\/|$)/.test(location.hash)) {
  const l = document.createElement("link");
  l.rel = "preload";
  l.as = "fetch";
  l.crossOrigin = "anonymous";
  l.href = "/api/carte";
  document.head.appendChild(l);
}
