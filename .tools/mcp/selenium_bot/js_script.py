SNAPSHOT_JS = """
let i = 0;
const sel = 'a,button,input,select,textarea,[role=button],[role=link],[role=menuitem],[onclick]';
const out = [];
const cssPath = el => {
  const parts = [];
  while (el && el.nodeType === Node.ELEMENT_NODE) {
    let part = el.tagName.toLowerCase();
    let index = 1;
    for (let sibling = el.previousElementSibling; sibling; sibling = sibling.previousElementSibling) {
      if (sibling.tagName === el.tagName) index++;
    }
    part += `:nth-of-type(${index})`;
    parts.unshift(part);
    el = el.parentElement;
  }
  return parts.join(' > ');
};
for (const el of document.querySelectorAll(sel)) {
  const r = el.getBoundingClientRect();
  const st = getComputedStyle(el);
  if (r.width === 0 || r.height === 0 || st.visibility === 'hidden' || st.display === 'none') continue;
  i++;
  const selector = cssPath(el);
  out.push({
    selector, tag: el.tagName.toLowerCase(), type: el.type || '',
    text: (el.innerText || el.value || '').trim().slice(0, 100),
    placeholder: el.placeholder || '', name: el.name || '',
    aria: el.getAttribute('aria-label') || '', disabled: !!el.disabled
  });
  if (i >= 100) break;
}
return out;
"""

LIST_SUMMARY_JS = """
document.querySelectorAll('[data-agent-list-ref]').forEach(e => e.removeAttribute('data-agent-list-ref'));
const visible = e => {
  const r = e.getBoundingClientRect();
  const s = getComputedStyle(e);
  return r.width > 0 && r.height > 0 && s.display !== 'none' && s.visibility !== 'hidden';
};
const token = e =>
  e.tagName.toLowerCase() +
  '.' +
  [...e.classList]
    .filter(c => c.length < 40)
    .sort()
    .slice(0, 3)
    .join('.');
const shape = e =>
  token(e) + '>' + [...e.children].map(token).slice(0, 6).join('+');
const candidates = [];
let n = 0;

for (const el of document.querySelectorAll('body *')) {
  if (!visible(el) || el.children.length < 2) continue;
  const groups = new Map();
  for (const child of el.children) {
    if (!visible(child)) continue;
    const k = shape(child);
    groups.set(k, (groups.get(k) || 0) + 1);
  }

  let best;
  for (const entry of groups.entries()) {
    if (!best || entry[1] > best[1]) best = entry;
  }
  if (!best || best[1] < 2) continue;

  const ref = 'l' + ++n;
  el.setAttribute('data-agent-list-ref', ref);
  candidates.push({
    ref,
    tag: el.tagName.toLowerCase(),
    class: [...el.classList].slice(0, 4).join(' '),
    aria: el.getAttribute('aria-label') || '',
    text: (el.innerText || '')
      .trim()
      .replace(/\\s+/g, ' ')
      .slice(0, 100),
    repeated_count: best[1],
    item_shape: best[0],
    sample: [...el.children]
      .filter(visible)
      .slice(0, 2)
      .map(x => (x.innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 100)),
  });
  if (n >= 40) break;
}

return candidates;
"""

LIST_COUNT_JS = """
const el = document.querySelector(
  '[data-agent-list-ref="' + CSS.escape(arguments[0]) + '"]'
);
if (!el) {
  return { error: '列表ref不存在或已过期，请重新获取列表摘要' };
}

const visible = e => {
  const rect = e.getBoundingClientRect();
  const style = getComputedStyle(e);
  return (
    rect.width > 0 &&
    rect.height > 0 &&
    style.display !== 'none' &&
    style.visibility !== 'hidden'
  );
};

const token = e =>
  e.tagName.toLowerCase() +
  '.' +
  [...e.classList]
    .filter(className => className.length < 40)
    .sort()
    .slice(0, 3)
    .join('.');

const shape = e =>
  token(e) +
  '>' +
  [...e.children]
    .map(token)
    .slice(0, 6)
    .join('+');

const groups = new Map();
for (const child of el.children) {
  if (!visible(child)) continue;

  const key = shape(child);
  groups.set(key, (groups.get(key) || 0) + 1);
}

const best = [...groups.entries()].sort((a, b) => b[1] - a[1])[0];
return {
  count: best && best[1] >= 2 ? best[1] : 0,
  item_shape: best ? best[0] : null,
};
"""
