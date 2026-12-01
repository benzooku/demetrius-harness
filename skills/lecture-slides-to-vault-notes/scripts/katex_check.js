// Prueft, ob alle Math-Formeln eines Notizpacks mit KaTeX fehlerfrei rendern.
// Setup:  npm install katex
// Aufruf:  node katex_check.js <ordner>
const fs = require('fs');
const path = require('path');
const katex = require('katex');

function walk(dir, out = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walk(p, out);
    else if (e.name.endsWith('.md')) out.push(p);
  }
  return out;
}

function lineOf(text, idx) { return text.slice(0, idx).split('\n').length; }

// Display zuerst ($$...$$), dann inline ($...$) im restlichen Text.
function extractMath(text) {
  const out = [];
  const noCode = text.replace(/```[\s\S]*?```/g, (m) => ' '.repeat(m.length));
  const disp = [...noCode.matchAll(/(?<!\\)\$\$([\s\S]*?)(?<!\\)\$\$/g)];
  for (const m of disp) out.push({ tex: m[1], kind: 'display', line: lineOf(noCode, m.index) });
  const masked = noCode.replace(/(?<!\\)\$\$[\s\S]*?(?<!\\)\$\$/g, (m) => ' '.repeat(m.length));
  const inl = [...masked.matchAll(/(?<!\\)\$((?:[^$\n]|\\\$)+?)(?<!\\)\$/g)];
  for (const m of inl) out.push({ tex: m[1], kind: 'inline', line: lineOf(masked, m.index) });
  return out;
}

const root = process.argv[2];
let total = 0, bad = 0;
for (const file of walk(root)) {
  const text = fs.readFileSync(file, 'utf8');
  for (const m of extractMath(text)) {
    total++;
    try {
      katex.renderToString(m.tex, { throwOnError: true, displayMode: m.kind === 'display' });
    } catch (e) {
      bad++;
      console.log(`${path.relative(root, file)}:${m.line} [${m.kind}] ${e.message.split('\n')[0]}`);
      console.log(`    $${m.tex}$`);
    }
  }
}
console.log(`\n${total} Formeln geprueft, ${bad} Fehler.`);
process.exit(bad ? 1 : 0);
