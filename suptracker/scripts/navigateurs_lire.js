// Reads every script the browser receives with a full JavaScript parser, for redteam_navigateurs.py (what iOS 15 cannot read or run).
//   node --expose-internals scripts/navigateurs_lire.js < {"textes": {file: source}, "table": navigateurs_ios15.json, "seuls": bool}   prints {file: [finding, …]}
// The files share their globals, as in the page; with "seuls", each is read as if it were alone (the mutants, which must not excuse one another).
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
const { textes: tous, table, seuls } = JSON.parse(require("fs").readFileSync(0, "utf8"));
const JS = new Set(table.js), API = new Set(table.api), GLOB = new Set(table.globaux), STAT = new Set(table.statiques), FEN = new Set(table.fenetre);
const tardive = (k) => GLOB.has(k) || FEN.has(k);                     // a name of the window itself
const NAV = new Set(["navigator", "window", "document", "screen", "location", "history", "performance", "globalThis", "self", "visualViewport"]);
const ARRIERE = /\(\?<(?:[=!]|$)/;                                  // also « (?< » at the end of a piece: the rest may be added
const GROUPE = /\(\?(?:[ims]+(?:-[ims]*)?|-[ims]+):/;                    // (?i: … iOS 18.4
const clair = (s) => s.replace(/\\[^]/g, "..");                         // a pattern without its escaped characters
const SELECTEUR = /:(?:has\(|focus-visible|modal|popover-open|user-invalid|user-valid|open\b|state\()/;    // querySelector throws on a selector it does not know
const FN = (n) => !!n && (n.type === "FunctionExpression" || n.type === "ArrowFunctionExpression");
const nom = (m) => (m.type !== "MemberExpression" ? null : !m.computed ? m.property.name : m.property.type === "Literal" ? String(m.property.value) : null);

const global = (x) => x.type === "Identifier" && (x.name === "window" || x.name === "globalThis" || (x.name === "self" && !declares.has("self")));
// The name of a global object, written alone or on the window; null for anything of the site's
const objet = (x) => (x.type === "Identifier" ? (global(x) ? "window" : declares.has(x.name) ? null : x.name) : x.type === "MemberExpression" && global(x.object) ? nom(x) : null);
const proto = (x) => (x.type === "MemberExpression" && nom(x) === "prototype" ? objet(x.object) : null);
// Does the page bring its own `k` for what is read on `o`? « String.prototype.at » is no help to a list; of an unknown thing, `at` must be there for a list
const sien = (x) => (x.type === "ArrayExpression" ? "Array" : x.type === "TemplateLiteral" || (x.type === "Literal" && typeof x.value === "string") ? "String" : proto(x));
function apporte(o, k) {
  const x = objet(o), p = sien(o);
  if (x) return pallies.has(x === "window" ? k : `${x}.${k}`);
  return p ? pallies.has(`${p}.prototype.${k}`) : k === "at" ? pallies.has("Array.prototype.at") : [...pallies].some((n) => n.endsWith(`.prototype.${k}`));
}
// Is `k`, read on `o`, later than iOS 15.0 for sure, whoever calls it? « Object.hasOwn », « Array.prototype.at », « window.structuredClone »
function fixe(o, k) {
  const x = objet(o), p = proto(o);
  if (apporte(o, k)) return false;
  if (x === "window") return tardive(k) && !declares.has(k);
  if (x) return STAT.has(`${x}.${k}`);
  return !!p && (STAT.has(`${p}.${k}`) || JS.has(k) || API.has(k));
}

// What a test says of `n`: "T", it is there when the test is true; "F", when it is false; null, nothing
function dit(t, n) {
  if (!t) return null;
  const lu = (x) => (x.type === "ChainExpression" ? lu(x.expression) : x.type === "Identifier" ? x.name === n : nom(x) === n);
  if (lu(t)) return "T";
  if (t.type === "UnaryExpression" && t.operator === "!") { const d = dit(t.argument, n); return d && (d === "T" ? "F" : "T"); }
  if (t.type === "BinaryExpression") {
    if (t.operator === "in") return t.left.type === "Literal" && t.left.value === n ? "T" : null;
    const rien = (x) => (x.type === "Identifier" && x.name === "undefined") || (x.type === "UnaryExpression" && x.operator === "void")
      || (/^[!=]=$/.test(t.operator) && x.type === "Literal" && x.raw === "null");
    if (/^[!=]==?$/.test(t.operator) && ((lu(t.left) && rien(t.right)) || (lu(t.right) && rien(t.left)))) return t.operator[0] === "=" ? "F" : "T";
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
const sort = (s) => !!s && (/^(Return|Throw|Continue|Break)Statement$/.test(s.type) || (s.type === "BlockStatement" && sort(s.body[s.body.length - 1]))
  || (s.type === "IfStatement" && sort(s.consequent) && sort(s.alternate)));
// Is `n` missing for sure when the test `t` is true?
const manque = (t, n) => dit(t, n) === "F" || (!!t && t.type === "LogicalExpression" && t.operator === "&&" && (manque(t.left, n) || manque(t.right, n)));
const autour = (anc) => [...anc].reverse().find((a) => a.type.includes("Function") || a.type === "Program");
const CADRE = /^(Program|BlockStatement|SwitchStatement|For(In|Of)?Statement)$|Function/;
const cadre = (anc) => [...anc].reverse().find((a) => CADRE.test(a.type));
// The function or the block that declares the variable `v` seen from `anc`; undefined, one of the whole page
const lien = (anc, v) => [...anc].reverse().find((a) => portees.has(a) && portees.get(a).has(v));
// Is this use of `k`, which may be `undefined`, ready for it? Said once, for a late name and for the variable or the property that keeps it
function pret(anc, k) {
  const n = anc[anc.length - 1], p = anc[anc.length - 2] || {};
  return (p.optional && (p.callee === n || p.object === n)) || eprouve(anc) || garde(anc, k);
}
const pretTire = (q, anc, k) => q.value.type === "AssignmentPattern" || garde(anc, k) || (q.value.type === "Identifier" && tenu(q.value.name, anc));      // const { k } = o
// The variable that holds the object `x` seen from `anc`, as [its name, its function or block]. null: none; undefined: a `this` nobody can tell
function porteur(x, anc) {
  if (global(x)) return ["window"];
  if (x.type === "Identifier") return [x.name, lien(anc, x.name)];
  if (x.type === "MemberExpression") return global(x.object) && nom(x) ? [nom(x)] : null;
  let i = anc.includes(x) ? anc.lastIndexOf(x) : anc.length;
  if (x.type === "ThisExpression") {                                   // { f() { this… } } and o.f = function () { this… }
    do i--; while (i > 0 && (!anc[i].type.includes("Function") || anc[i].type === "ArrowFunctionExpression"));
    const p = anc[i - 1];
    if (!p) return ["window"];
    if (p.type === "AssignmentExpression" && p.left.type === "MemberExpression") return porteur(p.left.object, anc.slice(0, i));
    if (p.type !== "Property") return p.type === "MethodDefinition" ? null : undefined;
    i -= 2;
  } else if (x.type !== "ObjectExpression") return null;
  const la = donnee(anc[i - 1])[0];
  return la ? porteur(la, anc.slice(0, i)) : null;
}
const donnee = (p) => (p.type === "VariableDeclarator" ? [p.id, p.init] : p.type === "AssignmentExpression" ? [p.left, p.right] : []);      // [what receives, what is given]
const meme = (a, b) => (a && b ? a[0] === b[0] && a[1] === b[1] : !a && !b);
const sansSuite = (x) => x.properties.every((q) => q.type === "Property");        // no « ...rest »
// Does this use of a variable leave its object to it alone: declared, given an object written there, read through, or taken apart?
function seul(n, anc) {
  const p = anc[anc.length - 2], haut = anc[anc.length - 3], [la, r] = donnee(p);
  if (p.type === "MemberExpression") return p.object === n;
  if (la === n && !r) return !/^For(In|Of)/.test(anc[anc.length - 4].type);
  if (la === n) return r.type === "ObjectExpression" && sansSuite(r) && (p.type === "VariableDeclarator" || haut.type === "ExpressionStatement");
  return r === n && la.type === "ObjectPattern" && sansSuite(la);
}
// Is EVERY use of what keeps a late name ready for `undefined`? The variable `v` seen from `anc`, or the property `v` set on the object `o`: read on the variable that alone
// holds this object; when none does, on any object. Nothing uses it here: no. `nue`: where the first use that is not ready is
function tenu(v, anc, o) {
  const q = o ? porteur(o, anc) : [v, lien(anc, v)], fen = !!o && global(o), page = fen || (!o && !q[1]);
  if (encours.some(([w, c, a]) => w === v && a === !o && meme(c, q))) return true;       // a = b; b = a
  encours.push([v, q, !o]);
  const vus = [];                                                       // [is it read on what holds it, where it is not ready]
  let fuit = !q, ecrit = fen;
  for (const [f, arbre] of Object.entries(arbres)) walk.fullAncestor(arbre, (n, _, a, type) => {
    const [la, r] = donnee(a[a.length - 2] || {}), chez = (x) => { const h = porteur(x, a); return h === undefined || (!!h && meme(h, q)); };
    const vu = (ici, bon) => { nue = null; vus.push([ici, bon() ? null : nue || `${f} line ${n.loc.start.line}`]); };
    const nu = n.type === "Identifier" && type !== "VariablePattern" && n.name === v && (o ? fen && !lien(a, v) : lien(a, v) === q[1]);
    if (la !== n) {
      if (nu || (page && nom(n) === v && global(n.object))) vu(true, () => pret(a, v));
      else if (o && nom(n) === v) vu(chez(n.object), () => pret(a, v));
    }
    if (o && n.type === "ObjectPattern") for (const t of n.properties) if (t.type === "Property" && !t.computed && nomCle(t) === v) vu(la === n && !!r && chez(r), () => pretTire(t, a, v));
    if (o && q && !fen && (n.type === "ThisExpression" || n.name === q[0] || nom(n) === q[0]) && meme(porteur(n, a) || [], q)) { if (!seul(n, a)) fuit = true; else if (la === n) ecrit = true; }
  });
  encours.pop();
  const comptes = vus.filter(([ici]) => ici || fuit || !ecrit);
  nue = (comptes.find(([, ou]) => ou) || [])[1] || null;
  return comptes.length > 0 && !nue;
}
// « || null » replaces nothing: null, undefined, void 0, false, 0, "", or a chain that ends with one
const creux = (x) => (x.type === "LogicalExpression" && x.operator !== "&&" ? creux(x.right)
  : (x.type === "Literal" && !x.value && !x.regex && !x.bigint) || (x.type === "Identifier" && x.name === "undefined") || (x.type === "UnaryExpression" && x.operator === "void"));
// A name that is only read gives `undefined`, no error: is it read to be tested, replaced, or kept in something whose every use is ready for it?
function eprouve(anc) {
  for (let i = anc.length - 2; i >= 0; i--) {
    const p = anc[i], x = anc[i + 1];
    if (p.type === "ChainExpression" || (p.type === "LogicalExpression" && (p.right === x || (p.operator !== "&&" && creux(p.right)))) || (p.type === "ConditionalExpression" && p.test !== x)) continue;
    if (/^(Unary|Logical|Conditional)Expression$|^(Expression|If|While)Statement$/.test(p.type)) return true;
    if (p.type === "BinaryExpression") return /^[!=]==?$/.test(p.operator);
    if (p.type === "CallExpression") return p.callee !== x && p.callee.type === "Identifier" && p.callee.name === "Boolean";
    if (p.type === "Property") return !p.computed && p.value === x && tenu(nomCle(p), anc.slice(0, i), anc[i - 1]);
    const la = p.type === "VariableDeclarator" ? p.id : p.type === "AssignmentExpression" ? p.left : null;
    if (!la || la === x || !(la.type === "Identifier" ? tenu(la.name, anc.slice(0, i + 1)) : nom(la) && tenu(nom(la), anc.slice(0, i + 1), la.object))) return false;
    if (p.type === "VariableDeclarator") return true;                 // a = b = Object.hasOwn: then what `a` is
  }
  return false;
}
// own = own || …, own ??= …; under « if (!own) », own = …: from there on the variable holds something, unless it is given the late name itself
function donne(s, n, vide) {
  if (s.type === "BlockStatement") return s.body.some((x) => donne(x, n, vide));
  const { type, operator, left, right: r } = s.expression || {};
  if (type !== "AssignmentExpression" || left.type !== "Identifier" || left.name !== n || creux(r) || (r.type === "MemberExpression" && fixe(r.object, nom(r)))) return false;
  return vide || /^(\|\||\?\?)=$/.test(operator) || (r.type === "LogicalExpression" && r.operator !== "&&" && dit(r.left, n) === "T");
}
// Is this use reached only when the browser has `n`? `anc`: from the script down to the use. A `try` is not a guard: what follows it is lost
function garde(anc, n) {
  for (let i = anc.length - 2; i >= 0; i--) {
    const p = anc[i], x = anc[i + 1];
    if (i === anc.length - 2 && p.type === "CallExpression" && p.optional && p.callee === x && x.type !== "Identifier") return true;     // x.n?.(), not n?.(): a name nobody declares is an error
    if (p.type === "ConditionalExpression" || p.type === "IfStatement") {
      const d = dit(p.test, n);
      if ((d === "T" && p.consequent === x) || (d === "F" && p.alternate === x)) return true;
    }
    if (p.type === "LogicalExpression" && p.right === x && dit(p.left, n) === (p.operator === "&&" ? "T" : p.operator === "||" ? "F" : "-")) return true;
    const suite = p.type === "BlockStatement" || p.type === "Program" ? p.body : p.type === "SwitchCase" && p.test !== x ? p.consequent : [];
    for (const s of suite) {
      if (s === x) break;
      const d = s.type === "IfStatement" ? dit(s.test, n) : null;
      if ((d === "F" && (sort(s.consequent) || donne(s.consequent, n, true))) || (d === "T" && sort(s.alternate)) || donne(s, n)) return true;     // if (!x.n) return;
    }
  }
  return false;
}

// Does this code run as soon as the script does: in no function, or in one called where it is written?
const aussitot = (anc) => anc.every((f, i) => {
  const p = anc[i - 1], q = anc[i - 2];
  return !f.type.includes("Function") || (!f.async && !f.generator && ((p.type === "CallExpression" && p.callee === f)
    || (/^(call|apply)$/.test(nom(p)) && p.object === f && q.type === "CallExpression" && q.callee === p)));
});
const nomCle = (q) => String(q.key.name || q.key.value);
let nue = null;
const arbres = {}, portees = new Map(), encours = [];                  // portees: the names each function or block declares, the page's left out
const out = {}, declares = new Set(), propres = new Set(), pallies = new Set(), tires = new Set();
// A pattern and its flags, both known: as a literal they go through the parser, which knows what 2021 had. Null when it reads them
function motif(source, drapeaux) {
  const s = source.replace(/\\[^]|[/\n\r\u2028\u2029]/g, (c) => (c === "/" ? "\\/" : /^\\?[\n\r\u2028\u2029]$/.test(c) ? "\\n" : c)) || "(?:)";
  try { acorn.parse(`/${s}/${drapeaux}`, { ecmaVersion: 2021 }); return null; } catch (e) { return e.message; }
}
const fixeTexte = (x) => (!x ? "" : x.type === "Literal" && typeof x.value === "string" ? x.value : x.type === "TemplateElement" ? x.value.cooked || ""
  : x.type === "TemplateLiteral" && !x.expressions.length ? x.quasis[0].value.cooked : null);
const morceaux = (x) => (!x ? [] : x.type === "BinaryExpression" && x.operator === "+" ? [...morceaux(x.left), ...morceaux(x.right)]
  : x.type === "ConditionalExpression" ? [...morceaux(x.consequent), ...morceaux(x.alternate)]
  : x.type === "TemplateLiteral" ? x.quasis.map(fixeTexte) : [fixeTexte(x) || ""]);
// const structuredClone = window.structuredClone: the name is still the window's
const deLa = (id, i, k) => !!i && id.type === "Identifier" && id.name === k && tardive(k) && !!tires.add(k);

function lit(textes) {
Object.keys(arbres).forEach((f) => delete arbres[f]);
portees.clear(); declares.clear(); propres.clear(); pallies.clear(); tires.clear();
for (const [f, src] of Object.entries(textes)) {
  out[f] = [];
  try { arbres[f] = acorn.parse(src, { ecmaVersion: 2021, locations: true }); } catch (e) { out[f].push(`syntax iOS 15 cannot read: ${e.message}`); continue; }
  const lie = (p, ou) => { if (!p) return; if (p.type === "Identifier") { declares.add(p.name); if (ou.type !== "Program") portees.set(ou, (portees.get(ou) || new Set()).add(p.name)); }
    else if (p.type === "ObjectPattern") p.properties.forEach((q) => lie(q.value || q.argument, ou)); else if (p.type === "ArrayPattern") p.elements.forEach((q) => lie(q, ou));
    else if (p.type === "AssignmentPattern") lie(p.left, ou); else if (p.type === "RestElement") lie(p.argument, ou); };
  walk.fullAncestor(arbres[f], (n, _, anc) => {
    const ici = n.type === "VariableDeclarator" && anc[anc.length - 2].kind === "var" ? autour(anc) : cadre(n.type === "FunctionDeclaration" ? anc.slice(0, -1) : anc);
    if (n.type === "VariableDeclarator" && n.init && n.id.type === "ObjectPattern" && objet(n.init) === "window")
      n.id.properties.forEach((q) => { if (!(q.type === "Property" && !q.computed && deLa(q.value, n.init, nomCle(q)))) lie(q.value || q.argument, ici); });
    else if (n.type === "VariableDeclarator" && n.init && n.init.type === "MemberExpression" && global(n.init.object) && deLa(n.id, n.init, nom(n.init))) { /* not the site's */ }
    else if (n.type === "VariableDeclarator" || n.type === "ClassDeclaration") lie(n.id, ici);
    if (n.type.includes("Function")) { lie(n.id, ici); n.params.forEach((q) => lie(q, n)); }
    if (n.type === "CatchClause") lie(n.param, n);
    if (n.type === "Property" && FN(n.value) && !n.computed) propres.add(String(n.key.name || n.key.value));
    if (n.type === "MethodDefinition" && !n.computed) propres.add(n.key.name);
    if (n.type === "AssignmentExpression" && n.left.type === "MemberExpression" && FN(n.right)) {
      const k = nom(n.left), o = n.left.object;
      // what is set on the browser's own objects is not a name of the site's
      if (k && !(API.has(k) && ((o.type === "MemberExpression" && nom(o) === "prototype") || (NAV.has(objet(o)) && objet(o) !== "window")))) propres.add(k);
    }
    // a page's own version, given only where there is none; in a function nobody may ever call, it helps nobody
    if (n.type === "AssignmentExpression" && n.left.type === "MemberExpression" && nom(n.left) && aussitot(anc)) {
      const k = nom(n.left), o = n.left.object, r = n.right, x = objet(o);
      if (x === "window" && n.operator === "=" && !FN(r)) declares.add(k);                            // a global of the site's own, or « window.n = window.n || … »
      const repli = n.operator === "||=" || n.operator === "??=" ? FN(r) : r.type === "LogicalExpression" && r.operator !== "&&" && dit(r.left, k) === "T" && FN(r.right);
      if ((x || proto(o)) && (repli || (FN(r) && anc.some((a, i) => a.type === "IfStatement" && a.consequent === anc[i + 1] && manque(a.test, k)))))
        pallies.add(x === "window" ? k : x ? `${x}.${k}` : `${proto(o)}.prototype.${k}`);
    }
  });
}
for (const [f, arbre] of Object.entries(arbres)) {
  const PAS = "is later than iOS 15.0, and nothing checks it is there", absent = (n, k) => ajoute(n, `${k} ${PAS}${nue ? ` (kept, then used without a test: ${nue})` : ""}`);
  const ajoute = (n, t) => out[f].push(`line ${n.loc.start.line}: ${t}`);
  walk.fullAncestor(arbre, (n, _, anc) => {
    const pere = anc[anc.length - 2] || {};
    nue = null;
    if (n.type === "Literal" && n.regex && ARRIERE.test(clair(n.regex.pattern))) ajoute(n, `lookbehind in /${n.regex.pattern.slice(0, 40)}/: the whole script is refused`);
    const txt = n.type === "Literal" && typeof n.value === "string" ? n.value : n.type === "TemplateElement" ? n.value.cooked || "" : "";
    if (ARRIERE.test(txt)) ajoute(n, `lookbehind in a text: ${txt.slice(0, 40)}`);
    if (GROUPE.test(clair(txt))) ajoute(n, `a group iOS 15 cannot read, in a text: ${txt.slice(0, 40)}`);
    if (SELECTEUR.test(txt)) ajoute(n, `a selector iOS 15.0 does not know: ${txt.slice(0, 60)}`);
    if ((n.type === "NewExpression" || n.type === "CallExpression") && objet(n.callee) === "RegExp" && n.arguments.length) {
      const [a, b] = n.arguments, essai = anc.some((t, i) => t.type === "TryStatement" && t.handler && t.block === anc[i + 1] && !anc.slice(i).some(FN));    // try { new RegExp("", "v"); } catch only asks
      const s = fixeTexte(a), d = fixeTexte(b), faute = s !== null && d !== null ? motif(s, d) : null;
      if (faute && !essai) ajoute(n, `a RegExp iOS 15 cannot read: ${faute}`);
      else if (!essai && morceaux(b).some((x) => /[dv]/.test(x))) ajoute(n, "a RegExp iOS 15 cannot read: the flag d or v");
    }
    // const { hasOwn } = Object
    const sac = n.type === "VariableDeclarator" ? [n.id, n.init] : n.type === "AssignmentExpression" || n.type === "AssignmentPattern" ? [n.left, n.right] : [];
    if (sac[1] && sac[0].type === "ObjectPattern") for (const q of sac[0].properties) {
      const k = q.type === "Property" && !q.computed ? nomCle(q) : null, x = objet(sac[1]);
      if (k && (fixe(sac[1], k) || (NAV.has(x) && x !== "window" && API.has(k) && !apporte(sac[1], k)))
        && !pretTire(q, anc, k)) absent(q, `{ ${k} }`);
    }
    if (n.type === "MemberExpression") {
      const k = nom(n), o = n.object;
      if (!k || apporte(o, k) || (pere.type === "AssignmentExpression" && pere.left === n)) return;
      const x = objet(o);
      if (x === "window" && declares.has(k)) return;
      // what a late object holds is there when it is: the object itself is looked at
      if ((x && tardive(x)) || (o.type === "MemberExpression" && objet(o.object) === "window" && tardive(nom(o)))) return;
      const haut = anc[anc.length - 3] || {};
      const prete = pere.type === "MemberExpression" && pere.object === n && /^(call|apply|bind)$/.test(nom(pere)) && haut.type === "CallExpression" && haut.callee === pere;   // l.at.call(m, -1)
      const appel = ((pere.type === "CallExpression" || pere.type === "NewExpression") && pere.callee === n) || prete;
      const sur = fixe(o, k);
      // a name the site gives to a function of its own is its own, except the language's (`at`, `findLast`…)
      const tard = sur || (appel && (JS.has(k) || (API.has(k) && !propres.has(k))))
        || (pere.type === "MemberExpression" && pere.object === n && API.has(k) && o.type === "Identifier" && NAV.has(o.name) && !declares.has(o.name));
      if (tard && !pret(anc, k)) absent(n, `.${k}`);
    }
    if (n.type === "Identifier" && tardive(n.name) && !declares.has(n.name) && !pallies.has(n.name)
      && !(tires.has(n.name) && (pere.id === n || pere.type === "ObjectPattern" || pere.optional || eprouve(anc)))          // taken from the window: undefined, no error, when it is only tested
      && !(pere.type === "AssignmentExpression" && pere.left === n) && !(pere.type === "UnaryExpression" && pere.operator === "typeof")
      && !(pere.type === "MemberExpression" && pere.property === n && !pere.computed) && !(pere.type === "Property" && pere.key === n && !pere.shorthand)
      && !/^(Labeled|Break|Continue)/.test(pere.type) && pere.type !== "MethodDefinition" && !garde(anc, n.name)) absent(n, n.name);
  });
}
}
if (seuls) for (const [f, src] of Object.entries(tous)) lit({ [f]: src });
else lit(tous);
console.log(JSON.stringify({ parseur: acorn.version, pallies: [...pallies], out }));
