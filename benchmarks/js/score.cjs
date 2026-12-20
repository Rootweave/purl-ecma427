// Scores packageurl-js on the official PURL test suite, per test group.
// Run: npm install && npm run score
const { PackageURL } = require('packageurl-js');
const fs = require('fs'), path = require('path');
const root = process.argv[2];
const files = []; (function walk(d) { for (const f of fs.readdirSync(d)) { const p = path.join(d, f); fs.statSync(p).isDirectory() ? walk(p) : p.endsWith('.json') && files.push(p); } })(root);
const res = {}; const fails = [];
const norm = (o) => ({ type: o.type ?? null, namespace: o.namespace ?? null, name: o.name ?? null, version: o.version ?? null,
  qualifiers: o.qualifiers && Object.entries(o.qualifiers).filter(([, v]) => v != null).length ? Object.fromEntries(Object.entries(o.qualifiers).filter(([, v]) => v != null).sort()) : null, subpath: o.subpath ?? null });
for (const f of files.sort()) for (const t of JSON.parse(fs.readFileSync(f)).tests) {
  const key = t.test_group; res[key] ??= [0, 0];
  let got, failed = false;
  try {
    if (t.test_type === 'parse') got = norm(PackageURL.fromString(t.input));
    else if (t.test_type === 'build') { const i = t.input; got = new PackageURL(i.type, i.namespace, i.name, i.version, i.qualifiers, i.subpath).toString(); }
    else got = PackageURL.fromString(t.input).toString();
  } catch (e) { failed = true; got = String(e).slice(0, 80); }
  let ok;
  if (t.expected_failure) ok = failed;
  else { const exp = t.expected_output; ok = !failed && JSON.stringify(got) === JSON.stringify(typeof exp === 'object' && exp ? norm(exp) : exp); }
  res[key][0] += ok ? 1 : 0; res[key][1]++;
  if (!ok) fails.push([t.test_case_id, t.test_type, JSON.stringify(t.input).slice(0, 90), JSON.stringify(t.expected_output ?? null).slice(0, 90), JSON.stringify(got).slice(0, 90)]);
}
let p = 0, n = 0; for (const k of Object.keys(res).sort()) { console.log(k, `${res[k][0]}/${res[k][1]}`); p += res[k][0]; n += res[k][1]; }
console.log('TOTAL', `${p}/${n}`);
if (process.argv[3] === '-v') for (const f of fails.slice(0, 30)) console.log(f.join(' | '));
