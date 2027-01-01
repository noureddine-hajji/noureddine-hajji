// Reads every script the browser receives with a full JavaScript parser, for redteam_navigateurs.py (what iOS 15 cannot read or run).
//   node --expose-internals scripts/navigateurs_lire.js < {"textes": {file: source}, "table": navigateurs_ios15.json}   prints {file: [finding, …]}
// The parser is acorn, the copy every Node carries for its own use (nothing to install; an installed acorn is the fallback). Asked for
// ECMAScript 2021, it refuses by itself every later syntax, flags and groups of the patterns included: class fields and static blocks, `#x in o`,
// top-level await, /v, /d, (?i:…). The one thing older than 2021 that iOS 15 lacks is the lookbehind (ES2018, iOS 16.4): looked for apart.
"use strict";
function parseur() {
  try { return [require("internal/deps/acorn/acorn/dist/acorn"), require("internal/deps/acorn/acorn-walk/dist/walk")]; } catch (_) { /* below */ }
  const a = require("acorn");
  return [a, require("acorn-walk")];
}
const [acorn, walk] = parseur();
const { textes, table } = JSON.parse(require("fs").readFileSync(0, "utf8"));
const JS = new Set(table.js), API = new Set(table.api), GLOB = new Set(table.globaux), STAT = new Set(table.statiques);
const NAV = new Set(["navigator", "window", "document", "screen", "location", "history", "performance", "globalThis", "self", "visualViewport"]);
const ARRIERE = /\(\?<(?:[=!]|$)/;                                  // also « (?< » at the end of a piece: the rest may be added
const SELECTEUR = /:(?:has\(|focus-visible|modal|popover-open|user-invalid|user-valid|open\b|state\()/;    // querySelector throws on a selector it does not know
const FN = (n) => !!n && (n.type === "FunctionExpression" || n.type === "ArrowFunctionExpression");
const nom = (m) => (m.type !== "MemberExpression" ? null : !m.computed ? m.property.name : m.property.type === "Literal" ? String(m.property.value) : null);

// What a test says of `n`: "T", it is there when the test is true; "F", when it is false; null, nothing
function dit(t, n) {
  if (!t) return null;
  const lu = (x) => (x.type === "ChainExpression" ? lu(x.expression) : x.type === "Identifier" ? x.name === n : nom(x) === n);
  if (lu(t)) return "T";
  if (t.type === "UnaryExpression" && t.operator === "!") { const d = dit(t.argument, n); return d && (d === "T" ? "F" : "T"); }
  if (t.type === "BinaryExpression") {
    if (t.operator === "in") return t.left.type === "Literal" && t.left.value === n ? "T" : null;
    const [a, b] = t.left.type === "UnaryExpression" ? [t.left, t.right] : [t.right, t.left];
    if (a.type !== "UnaryExpression" || a.operator !== "typeof" || !lu(a.argument) || b.type !== "Literal" || !/^[!=]==?$/.test(t.operator)) return null;
    return (b.value === "undefined") === (t.operator[0] === "=") ? "F" : "T";
  }
  if (t.type === "LogicalExpression") {
    const veut = t.operator === "&&" ? "T" : t.operator === "||" ? "F" : null;
    return veut && (dit(t.left, n) === veut || dit(t.right, n) === veut) ? veut : null;
  }
  return null;
}
const sort = (s) => !!s && (/^(Return|Throw|Continue|Break)Statement$/.test(s.type) || (s.type === "BlockStatement" && sort(s.body[s.body.length - 1])));
// Is this use reached only when the browser has `n`? `anc`: from the script down to the use. A `try` is not a guard: what follows it is lost
function garde(anc, n) {
  for (let i = anc.length - 2; i >= 0; i--) {
    const p = anc[i], x = anc[i + 1];
    if (p.type === "CallExpression" && p.optional && p.callee === x) return true;                    // x.n?.()
    if (p.type === "ConditionalExpression" || p.type === "IfStatement") {
      const d = dit(p.test, n);
      if ((d === "T" && p.consequent === x) || (d === "F" && p.alternate === x)) return true;
    }
    if (p.type === "LogicalExpression" && p.right === x && dit(p.left, n) === (p.operator === "&&" ? "T" : p.operator === "||" ? "F" : "-")) return true;
    if (p.type === "BlockStatement" || p.type === "Program") for (const s of p.body) {
      if (s === x) break;
      if (s.type === "IfStatement" && dit(s.test, n) === "F" && sort(s.consequent)) return true;     // if (!x.n) return;
    }
  }
  return false;
}

const arbres = {}, out = {}, declares = new Set(), propres = new Set(), pallies = new Set();
for (const [f, src] of Object.entries(textes)) {
  out[f] = [];
  try { arbres[f] = acorn.parse(src, { ecmaVersion: 2021, locations: true }); } catch (e) { out[f].push(`syntax iOS 15 cannot read: ${e.message}`); continue; }
  const lie = (p) => { if (!p) return; if (p.type === "Identifier") declares.add(p.name); else if (p.type === "ObjectPattern") p.properties.forEach((q) => lie(q.value || q.argument));
    else if (p.type === "ArrayPattern") p.elements.forEach(lie); else if (p.type === "AssignmentPattern") lie(p.left); else if (p.type === "RestElement") lie(p.argument); };
  walk.fullAncestor(arbres[f], (n, _, anc) => {
    if (n.type === "VariableDeclarator" || n.type === "ClassDeclaration") lie(n.id);
    if (n.type.includes("Function")) { lie(n.id); n.params.forEach(lie); }
    if (n.type === "CatchClause") lie(n.param);
    if (n.type === "Property" && FN(n.value) && !n.computed) propres.add(String(n.key.name || n.key.value));
    if (n.type === "MethodDefinition" && !n.computed) propres.add(n.key.name);
    if (n.type === "AssignmentExpression" && n.left.type === "MemberExpression" && FN(n.right)) {
      const k = nom(n.left), o = n.left.object;
      if (k && o.type === "MemberExpression" && nom(o) === "prototype" && API.has(k)) {              // a page's own version, given only where there is none
        if (anc.some((a) => a.type === "IfStatement" && dit(a.test, k) === "F" || a.type === "IfStatement" && a.test.type === "LogicalExpression" && dit(a.test.right, k) === "F")) pallies.add(k);
      } else if (k) propres.add(k);
    }
  });
}
for (const [f, arbre] of Object.entries(arbres)) {
  const ajoute = (n, t) => out[f].push(`line ${n.loc.start.line}: ${t}`);
  walk.fullAncestor(arbre, (n, _, anc) => {
    const pere = anc[anc.length - 2] || {};
    if (n.type === "Literal" && n.regex && ARRIERE.test(n.regex.pattern.replace(/\\./g, ".."))) ajoute(n, `lookbehind in /${n.regex.pattern.slice(0, 40)}/: the whole script is refused`);
    const txt = n.type === "Literal" && typeof n.value === "string" ? n.value : n.type === "TemplateElement" ? n.value.cooked || "" : "";
    if (ARRIERE.test(txt)) ajoute(n, `lookbehind in a text: ${txt.slice(0, 40)}`);
    if (SELECTEUR.test(txt)) ajoute(n, `a selector iOS 15.0 does not know: ${txt.slice(0, 60)}`);
    if (n.type === "MemberExpression") {
      const k = nom(n), o = n.object;
      if (!k || pallies.has(k)) return;
      const appel = (pere.type === "CallExpression" || pere.type === "NewExpression") && pere.callee === n;
      const fixe = o.type === "Identifier" && !declares.has(o.name) && STAT.has(`${o.name}.${k}`);
      // a name the site gives to a function of its own is its own, except the language's (`at`, `findLast`…)
      const tard = fixe || (appel && (JS.has(k) || (API.has(k) && !propres.has(k))))
        || (pere.type === "MemberExpression" && pere.object === n && !pere.optional && API.has(k) && o.type === "Identifier" && NAV.has(o.name) && !declares.has(o.name));
      if (tard && !(appel && pere.optional) && !(fixe && !appel && dit(pere.test || pere.left || {}, k)) && !garde(anc, k)) ajoute(n, `.${k} is later than iOS 15.0, and nothing checks it is there`);
    }
    if (n.type === "Identifier" && GLOB.has(n.name) && !declares.has(n.name) && !(pere.type === "UnaryExpression" && pere.operator === "typeof")
      && !(pere.type === "MemberExpression" && pere.property === n && !pere.computed) && !(pere.type === "Property" && pere.key === n && !pere.shorthand)
      && !/^(Labeled|Break|Continue)/.test(pere.type) && pere.type !== "MethodDefinition" && !garde(anc, n.name)) ajoute(n, `${n.name} is later than iOS 15.0, and nothing checks it is there`);
  });
}
console.log(JSON.stringify({ parseur: acorn.version, pallies: [...pallies], out }));
