// Node module hooks that let plain Node load the TalkingLabs evaluation code outside its Jest setup.
//
// TalkingLabs is an Expo / React Native app: its source uses extension-less imports and imports React
// Native modules that cannot run in Node. These hooks (1) resolve "./x" to "./x.js" or "./x/index.js",
// (2) load the app's .js files as ES modules, and (3) replace imports of React, React Native, Expo and the
// app's UI folders (context, components, screens, navigation, services) with an inert stub. The domain
// logic the checks need (reference ranges, explanation checks, clinical notes, urgency sentences) is
// plain JavaScript and loads unchanged, so the checks run exactly as in `npm run eval:*`.
import { existsSync, readFileSync, statSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const STUB_SRC = 'const p=new Proxy(function(){},{get:(t,k)=>k==="__esModule"?true:(k===Symbol.toPrimitive?()=>"":p),apply:()=>p,construct:()=>p});export default p;';
const STUB = 'data:text/javascript,' + encodeURIComponent(STUB_SRC);
const BARE = /^(react|react-native|expo|expo-.*|@expo\/.*|@react-native.*|@react-navigation\/.*|react-native-.*)$/;
const LOCAL_UI = /\/(context|components|screens|navigation|services)\//;
const ROOT = process.env.TALKINGLABS_DIR ? path.resolve(process.env.TALKINGLABS_DIR) + path.sep : null;

const stubbed = (spec) => BARE.test(spec) || (spec.startsWith('.') && LOCAL_UI.test(spec + '/'));

export async function resolve(spec, ctx, next) {
  if (spec === 'clinjudge:stub') return { url: STUB, shortCircuit: true };
  if ((spec.startsWith('.') || spec.startsWith('/')) && ctx.parentURL?.startsWith('file:')) {
    const base = path.resolve(path.dirname(fileURLToPath(ctx.parentURL)), spec);
    for (const c of [base, base + '.js', path.join(base, 'index.js')]) {
      if (existsSync(c) && statSync(c).isFile()) return { url: pathToFileURL(c).href, shortCircuit: true };
    }
  }
  return next(spec, ctx);
}

// `import A, { b as c } from 'react-native'`  ->  `const A = __stub; const { b: c } = __stub;`
function rewrite(src) {
  let n = 0;
  const out = src.replace(/import\s+([\s\S]*?)\s+from\s+['"]([^'"]+)['"];?/g, (all, clause, spec) => {
    if (!stubbed(spec)) return all;
    n++;
    const parts = [];
    let rest = clause.trim();
    const ns = rest.match(/^\*\s+as\s+(\w+)$/);
    if (ns) return `const ${ns[1]} = __clinjudgeStub;`;
    const def = rest.match(/^(\w+)\s*(,|$)/);
    if (def) { parts.push(`const ${def[1]} = __clinjudgeStub;`); rest = rest.slice(def[0].length).trim(); }
    const named = rest.match(/^\{([\s\S]*)\}$/);
    if (named) parts.push(`const {${named[1].replace(/\b(\w+)\s+as\s+(\w+)/g, '$1: $2')}} = __clinjudgeStub;`);
    return parts.join(' ');
  });
  return n ? `import __clinjudgeStub from 'clinjudge:stub';\n${out}` : out;
}

export async function load(url, ctx, next) {
  if (url.endsWith('.json')) return next(url, { ...ctx, importAttributes: { type: 'json' } });
  const file = url.startsWith('file:') ? fileURLToPath(url) : '';
  if (ROOT && file.startsWith(ROOT) && file.endsWith('.js') && !file.includes(`${path.sep}node_modules${path.sep}`)) {
    return { format: 'module', source: rewrite(readFileSync(file, 'utf8')), shortCircuit: true };
  }
  return next(url, ctx);
}
