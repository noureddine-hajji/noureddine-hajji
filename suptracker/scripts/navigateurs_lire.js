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
const sort = (s) => !!s && (/^(Return|Throw|Continue|Break)Statement$/.test(s.type) || (s.type === "BlockStatement" && sort(s.body[s.body.length - 1])));
// Is `n` missing for sure when the test `t` is true?
const manque = (t, n) => dit(t, n) === "F" || (!!t && t.type === "LogicalExpression" && t.operator === "&&" && (manque(t.left, n) || manque(t.right, n)));
// Does the piece of code `bloc` ever ask whether the variable or the property `v` holds something?
function demande(bloc, v) {
  let oui = false;
  const s = (t) => { if (!t) return; if (t.type === "ChainExpression") s(t.expression); else if (t.type === "UnaryExpression") s(t.argument);
    else if (t.type === "LogicalExpression" || (t.type === "BinaryExpression" && /^[!=]==?$/.test(t.operator))) { s(t.left); s(t.right); }
    else if ((t.type === "Identifier" ? t.name : nom(t)) === v) oui = true; };
  walk.full(bloc, (n) => {
    if (n.type === "IfStatement" || n.type === "ConditionalExpression" || n.type === "WhileStatement") s(n.test);
    else if (n.type === "LogicalExpression") s(n.left);
    else if (n.type === "UnaryExpression" && (n.operator === "!" || n.operator === "typeof")) s(n.argument);
    else if (n.type === "BinaryExpression") s(n);
    else if (n.optional) s(n.callee || n.object);
  });
  return oui;
}
const autour = (anc) => [...anc].reverse().find((a) => a.type.includes("Function") || a.type === "Program");
// A name that is only read gives `undefined`, no error: is it read to be tested, replaced, or kept in something the code tests?
function eprouve(anc) {
  for (let i = anc.length - 2; i >= 0; i--) {
    const p = anc[i], x = anc[i + 1];
    if (p.type === "ChainExpression" || (p.type === "LogicalExpression" && p.right === x) || (p.type === "ConditionalExpression" && p.test !== x)) continue;
    if (p.type === "UnaryExpression" || p.type === "LogicalExpression" || p.type === "ExpressionStatement") return true;
    if (p.type === "IfStatement" || p.type === "ConditionalExpression" || p.type === "WhileStatement") return true;
    if (p.type === "BinaryExpression") return /^[!=]==?$/.test(p.operator);
    if (p.type === "CallExpression") return p.callee !== x && p.callee.type === "Identifier" && p.callee.name === "Boolean";
    const la = p.type === "VariableDeclarator" ? p.id : p.type === "AssignmentExpression" ? p.left : p.type === "Property" && !p.computed ? p.key : null;
    const v = la && (la.type === "Identifier" ? la.name : nom(la));
    return !!v && la !== x && demande(p.type === "VariableDeclarator" ? autour(anc.slice(0, i)) : anc[0], v);
  }
  return false;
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
    if (p.type === "BlockStatement" || p.type === "Program") for (const s of p.body) {
      if (s === x) break;
      if (s.type === "IfStatement" && dit(s.test, n) === "F" && sort(s.consequent)) return true;     // if (!x.n) return;
    }
  }
  return false;
}

const nomCle = (q) => String(q.key.name || q.key.value);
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
const arbres = {};
declares.clear(); propres.clear(); pallies.clear(); tires.clear();
for (const [f, src] of Object.entries(textes)) {
  out[f] = [];
  try { arbres[f] = acorn.parse(src, { ecmaVersion: 2021, locations: true }); } catch (e) { out[f].push(`syntax iOS 15 cannot read: ${e.message}`); continue; }
  const lie = (p) => { if (!p) return; if (p.type === "Identifier") declares.add(p.name); else if (p.type === "ObjectPattern") p.properties.forEach((q) => lie(q.value || q.argument));
    else if (p.type === "ArrayPattern") p.elements.forEach(lie); else if (p.type === "AssignmentPattern") lie(p.left); else if (p.type === "RestElement") lie(p.argument); };
  walk.fullAncestor(arbres[f], (n, _, anc) => {
    if (n.type === "VariableDeclarator" && n.init && n.id.type === "ObjectPattern" && objet(n.init) === "window")
      n.id.properties.forEach((q) => { if (!(q.type === "Property" && !q.computed && deLa(q.value, n.init, nomCle(q)))) lie(q.value || q.argument); });
    else if (n.type === "VariableDeclarator" && n.init && n.init.type === "MemberExpression" && global(n.init.object) && deLa(n.id, n.init, nom(n.init))) { /* not the site's */ }
    else if (n.type === "VariableDeclarator" || n.type === "ClassDeclaration") lie(n.id);
    if (n.type.includes("Function")) { lie(n.id); n.params.forEach(lie); }
    if (n.type === "CatchClause") lie(n.param);
    if (n.type === "Property" && FN(n.value) && !n.computed) propres.add(String(n.key.name || n.key.value));
    if (n.type === "MethodDefinition" && !n.computed) propres.add(n.key.name);
    if (n.type === "AssignmentExpression" && n.left.type === "MemberExpression" && FN(n.right)) {
      const k = nom(n.left), o = n.left.object;
      if (k && !(o.type === "MemberExpression" && nom(o) === "prototype" && API.has(k))) propres.add(k);
    }
    // a page's own version, given only where there is none
    if (n.type === "AssignmentExpression" && n.left.type === "MemberExpression" && nom(n.left)) {
      const k = nom(n.left), o = n.left.object, r = n.right, x = objet(o);
      if (x === "window" && n.operator === "=" && !FN(r)) declares.add(k);                            // a global of the site's own, or « window.n = window.n || … »
      const repli = n.operator === "||=" || n.operator === "??=" ? FN(r) : r.type === "LogicalExpression" && r.operator !== "&&" && dit(r.left, k) === "T" && FN(r.right);
      if ((x || proto(o)) && (repli || (FN(r) && anc.some((a, i) => a.type === "IfStatement" && a.consequent === anc[i + 1] && manque(a.test, k)))))
        pallies.add(x === "window" ? k : x ? `${x}.${k}` : `${proto(o)}.prototype.${k}`);
    }
  });
}
for (const [f, arbre] of Object.entries(arbres)) {
  const ajoute = (n, t) => out[f].push(`line ${n.loc.start.line}: ${t}`);
  walk.fullAncestor(arbre, (n, _, anc) => {
    const pere = anc[anc.length - 2] || {};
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
      const k = q.type === "Property" && !q.computed ? String(q.key.name || q.key.value) : null, x = objet(sac[1]);
      if (k && q.value.type !== "AssignmentPattern" && (fixe(sac[1], k) || (NAV.has(x) && x !== "window" && API.has(k) && !apporte(sac[1], k)))
        && !garde(anc, k) && !(q.value.type === "Identifier" && demande(autour(anc), q.value.name))) ajoute(q, `{ ${k} } is later than iOS 15.0, and nothing checks it is there`);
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
      if (tard && !(pere.optional && (pere.callee === n || pere.object === n)) && !eprouve(anc) && !garde(anc, k)) ajoute(n, `.${k} is later than iOS 15.0, and nothing checks it is there`);
    }
    if (n.type === "Identifier" && tardive(n.name) && !declares.has(n.name) && !pallies.has(n.name)
      && !(tires.has(n.name) && (pere.id === n || pere.type === "ObjectPattern" || pere.optional || eprouve(anc)))          // taken from the window: undefined, no error, when it is only tested
      && !(pere.type === "AssignmentExpression" && pere.left === n) && !(pere.type === "UnaryExpression" && pere.operator === "typeof")
      && !(pere.type === "MemberExpression" && pere.property === n && !pere.computed) && !(pere.type === "Property" && pere.key === n && !pere.shorthand)
      && !/^(Labeled|Break|Continue)/.test(pere.type) && pere.type !== "MethodDefinition" && !garde(anc, n.name)) ajoute(n, `${n.name} is later than iOS 15.0, and nothing checks it is there`);
  });
}
}
if (seuls) for (const [f, src] of Object.entries(tous)) lit({ [f]: src });
else lit(tous);
console.log(JSON.stringify({ parseur: acorn.version, pallies: [...pallies], out }));
