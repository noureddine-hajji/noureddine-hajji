"use strict";
// Audit 11, PR 10: an address « #/… » is a page of the app, but the server cannot see what follows « # » and sends the home page:
// a student opening their list saw the home for a second, and for good when app.js could not load. This small file runs before
// the first paint: the home stays hidden behind « Chargement… » (style.css, html.arrive) until app.js draws the page asked for.
if (/^#\/./.test(location.hash)) {
  document.documentElement.className = "arrive";
  const dire = () => {
    if (document.documentElement.className !== "arrive") return;      // app.js drew the page: nothing to say
    const v = document.getElementById("view"), p = document.createElement("p"), a = document.createElement("a");
    p.className = "card";
    p.setAttribute("role", "alert");
    p.textContent = "Cette page n'a pas pu se charger. Vérifiez votre connexion, puis rechargez-la. ";
    a.href = "/";
    a.textContent = "Aller à l'accueil";
    p.appendChild(a);
    v.replaceChildren(p);
    document.documentElement.className = "";
  };
  // app.js did not come, or came and could not run (an old browser); a page that arrives after 30 s still replaces the message
  addEventListener("error", (e) => {
    if (/\/static\/app\.js/.test((e.target && e.target.src) || e.filename || "")) dire();
  }, true);
  setTimeout(dire, 30000);
} else {
  // sprint 4: a page the server wrote stays readable without app.js, but its buttons do nothing: said above it
  addEventListener("error", (e) => {
    if (!/\/static\/app\.js/.test((e.target && e.target.src) || (/SyntaxError/.test(e.message) && e.filename) || "")) return;
    const p = document.createElement("p");
    p.className = "card";
    p.setAttribute("role", "alert");
    p.textContent = "Cette page n'a pas pu se charger en entier. Vérifiez votre connexion, puis rechargez-la.";
    document.getElementById("view").prepend(p);
  }, true);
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
