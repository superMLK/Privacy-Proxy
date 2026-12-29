import { $, api, fillTable, onSubmit, say } from './common.js';

async function show() {
  let members = null;
  try { members = await api('GET', '/api/admin/members'); } catch (e) { if (e.status !== 401 && e.status !== 403) throw e; }
  $('guest').hidden = !!members;
  $('admin').hidden = !members;
  if (!members) return;
  const person = (p) => [p.name, p.phone, p.address];
  fillTable($('members'), members.map((m) => [m.id, m.username, ...person(m.profile)]));
  fillTable($('orders'), (await api('GET', '/api/admin/orders'))
    .map((o) => [o.id, o.product, o.quantity, o.total, o.status, ...person(o.recipient)]));
}

onSubmit($('login'), async (f) => { await api('POST', '/api/admin/login', f); say('已登入'); await show(); });
$('logout').addEventListener('click', async () => { await api('POST', '/api/logout'); location.reload(); });
show().catch((e) => say(e.message));
