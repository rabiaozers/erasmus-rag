// Checks the application kit in web/kit.js: every template is bilingual and uses only known fields,
// filling in all fields leaves no placeholder behind, and the CV escapes HTML.   Run: node tests/test_kit.js
global.window = {};
global.localStorage = { getItem: () => null, setItem: () => {} };
require("../web/kit.js");
const { TEMPLATES, DETAILS, STEPS, SAMPLE_CV, cvHTML, fill } = window.ApplicationKit.data;
const keys = new Set(DETAILS.map(([k]) => k));
let problems = 0;
const fail = (msg) => { problems++; console.log("PROBLEM:", msg); };

const ids = new Set();
for (const tp of TEMPLATES) {
  if (ids.has(tp.id)) fail(`duplicate template id ${tp.id}`);
  ids.add(tp.id);
  for (const part of ["title", "when"]) if (!tp[part] || !tp[part].en || !tp[part].tr) fail(`${tp.id}: ${part} needs en and tr`);
  for (const [, key] of `${tp.subject} ${tp.body}`.matchAll(/\{(\w+)\}/g)) if (!keys.has(key)) fail(`${tp.id}: unknown field {${key}}`);
  const all = Object.fromEntries([...keys].map((k) => [k, `<${k}>`]));
  const filled = fill(`${tp.subject}\n${tp.body}`, all);
  if (/\{\w+\}/.test(filled)) fail(`${tp.id}: a placeholder was not filled`);
  const empty = fill(tp.body, {});
  if (/\{\w+\}/.test(empty)) fail(`${tp.id}: an empty field was left as {key} instead of [label]`);
  for (const s of tp.src || []) if (!/^igu-(internship|study)-2026:\d+$/.test(s)) fail(`${tp.id}: bad source ${s}`);
}
for (const [i, s] of STEPS.entries()) {
  if (!s.en || !s.tr) fail(`step ${i + 1} needs en and tr`);
  for (const src of s.src || []) if (!/^igu-(internship|study)-2026:\d+$/.test(src)) fail(`step ${i + 1}: bad source ${src}`);
}

const html = cvHTML(SAMPLE_CV);
if (!html.includes("Deniz Yılmaz") || !html.includes("<h2>Experience</h2>")) fail("sample CV does not render its sections");
const evil = cvHTML({ ...SAMPLE_CV, name: "<script>alert(1)</script>", experience: [] });
if (evil.includes("<script>alert")) fail("CV does not escape HTML");
if (evil.includes("<h2>Experience</h2>")) fail("an empty section is still shown");

console.log(`${TEMPLATES.length} templates, ${STEPS.length} steps checked, ${problems} problems`);
process.exit(problems ? 1 : 0);
