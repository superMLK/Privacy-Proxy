// 使用者資料一律以 textContent 放進頁面，不使用 innerHTML。
export const $ = (id) => document.getElementById(id);
export const say = (text) => { $('status').textContent = text; };

export async function api(method, path, body) {
  const response = await fetch(path, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body && JSON.stringify(body),
  });
  if (!response.ok) throw Object.assign(new Error(`操作失敗（${response.status}）`), { status: response.status });
  const text = await response.text();
  return text ? JSON.parse(text) : null;
}

export function fillTable(tbody, rows) {
  tbody.replaceChildren(...rows.map((cells) => {
    const tr = document.createElement('tr');
    for (const cell of cells) {
      const td = document.createElement('td');
      if (cell instanceof Node) td.append(cell); else td.textContent = cell;
      tr.append(td);
    }
    return tr;
  }));
}

export function onSubmit(form, action) {
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    try { await action(Object.fromEntries(new FormData(form))); } catch (e) { say(e.message); }
  });
}
