// For tests/test_js_names.py, run by Node with --expose-internals (Node has the parser acorn in it, so nothing is installed for this).
// In: {page: [{name, code}, ...]}, the scripts of each page. Out: {page: [[file, line, name, how], ...]}: each name that is read, called or
// written where no scope around it, no script of its page and nothing below in KNOWN has it.
const acorn = require('internal/deps/acorn/acorn/dist/acorn');
const pages = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {};
const names = p => !p ? [] : p.type === 'Identifier' ? [p.name] : p.type === 'ObjectPattern' ? p.properties.flatMap(q => names(q.value || q.argument)) : p.type === 'ArrayPattern' ? p.elements.flatMap(names)
  : p.type === 'AssignmentPattern' ? names(p.left) : p.type === 'RestElement' ? names(p.argument) : [];
const kids = n => Object.entries(n).filter(([k]) => k !== 'type').flatMap(([, v]) => Array.isArray(v) ? v.filter(x => x && x.type) : v && v.type ? [v] : []);
const FN = /^(FunctionDeclaration|FunctionExpression|ArrowFunctionExpression)$/;

// what a scope declares: let, const, class and (in a block) functions stay in it; var goes up to the function
function vars(n, into) { if (!n || FN.test(n.type)) return; if (n.type === 'VariableDeclaration' && n.kind === 'var') n.declarations.forEach(d => names(d.id).forEach(x => into.add(x))); kids(n).forEach(k => vars(k, into)); }
function own(list, into) { list.forEach(n => { if (n.type === 'VariableDeclaration') n.declarations.forEach(d => names(d.id).forEach(x => into.add(x))); else if (/^(Function|Class)Declaration$/.test(n.type)) into.add(n.id.name); }); }

function look(ast, top, file, code, found) {
  const has = (s, x) => s.some(q => q.has(x)) || top.has(x);
  const say = (n, how) => found.push([file, code.slice(0, n.start).split('\n').length, n.name, how]);
  const pattern = (p, s) => { if (!p) return; if (p.type === 'ObjectPattern') p.properties.forEach(q => { if (q.computed) go(q.key, s); pattern(q.value || q.argument, s); }); else if (p.type === 'ArrayPattern') p.elements.forEach(q => pattern(q, s)); else if (p.type === 'AssignmentPattern') { pattern(p.left, s); go(p.right, s); } else if (p.type === 'RestElement') pattern(p.argument, s); };
  function go(n, s) {
    if (!n) return;
    if (FN.test(n.type)) {
      const q = new Set(n.type === 'ArrowFunctionExpression' ? [] : ['arguments']); if (n.type === 'FunctionExpression' && n.id) q.add(n.id.name);
      n.params.forEach(p => names(p).forEach(x => q.add(x))); vars(n.body, q); if (n.body.type === 'BlockStatement') own(n.body.body, q);
      const t = [q, ...s]; n.params.forEach(p => pattern(p, t)); if (n.body.type === 'BlockStatement') n.body.body.forEach(k => go(k, t)); else go(n.body, t); return;
    }
    switch (n.type) {
      case 'Identifier': if (!has(s, n.name)) say(n, 'used'); return;
      case 'MemberExpression': go(n.object, s); if (n.computed) go(n.property, s); return;
      case 'Property': case 'MethodDefinition': case 'PropertyDefinition': if (n.computed) go(n.key, s); go(n.value, s); return;
      case 'LabeledStatement': go(n.body, s); return;
      case 'BreakStatement': case 'ContinueStatement': return;
      case 'UnaryExpression': if (n.operator === 'typeof' && n.argument.type === 'Identifier') return; break;     // (typeof x asks whether there is one)
      case 'VariableDeclaration': n.declarations.forEach(d => { pattern(d.id, s); go(d.init, s); }); return;
      case 'ClassDeclaration': case 'ClassExpression': { const t = [new Set(n.id ? [n.id.name] : []), ...s]; go(n.superClass, s); n.body.body.forEach(k => go(k, t)); return; }
      case 'BlockStatement': case 'StaticBlock': { const q = new Set(); own(n.body, q); n.body.forEach(k => go(k, [q, ...s])); return; }
      case 'SwitchStatement': { const q = new Set(); go(n.discriminant, s); own(n.cases.flatMap(c => c.consequent), q); n.cases.forEach(c => { go(c.test, [q, ...s]); c.consequent.forEach(k => go(k, [q, ...s])); }); return; }
      case 'ForStatement': case 'ForInStatement': case 'ForOfStatement': { const q = new Set(), h = n.init || n.left; if (h && h.type === 'VariableDeclaration') own([h], q); kids(n).forEach(k => go(k, [q, ...s])); return; }
      case 'CatchClause': { const q = new Set(names(n.param)); pattern(n.param, [q, ...s]); go(n.body, [q, ...s]); return; }
    }
    kids(n).forEach(k => go(k, s));
  }
  ast.body.forEach(n => go(n, []));
}

for (const [page, scripts] of Object.entries(pages)) {
  const top = new Set([...Object.getOwnPropertyNames(globalThis).filter(x => !['require', 'module', 'exports', 'global', 'process', 'Buffer'].includes(x)), 'undefined']);
  const trees = scripts.map(({ name, code }) => {
    const ast = acorn.parse(code, { ecmaVersion: 'latest', allowReturnOutsideFunction: true }); own(ast.body, top); ast.body.forEach(n => vars(n, top));
    for (const m of code.matchAll(/\bwindow\.([A-Za-z_$][\w$]*)\s*(?:\|\||\?\?|&&)?=(?!=)/g)) top.add(m[1]);     // window.X=...
    for (const m of code.matchAll(/^\s*G\.([A-Z]+)\s*=/gm)) top.add(m[1]);     // (the files a worker loads too: their G is self)
    for (const m of code.matchAll(/\bObject\.assign\(window,\s*\{([^{}]*)\}/g)) m[1].split(',').forEach(x => top.add(x.split(':')[0].trim()));
    return ast;
  });
  const found = []; scripts.forEach(({ name, code }, i) => look(trees[i], top, name, code, found)); out[page] = found;
}
process.stdout.write(JSON.stringify(out));
