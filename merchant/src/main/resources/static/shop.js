import { $, api, fillTable, onSubmit, say } from './common.js';

const profile = ({ name, phone, address }) => ({ name, phone, address });

async function show() {
  let me = null;
  try { me = await api('GET', '/api/me'); } catch (e) { if (e.status !== 401 && e.status !== 403) throw e; }
  $('guest').hidden = !!me;
  $('member').hidden = !me;
  if (!me) return;
  $('who').textContent = me.profile.name;
  for (const field of ['name', 'phone', 'address']) $('order').elements[field].value = me.profile[field];
  $('products').replaceChildren(...(await api('GET', '/api/products'))
    .map((p) => new Option(`${p.name}（${p.price} 元）`, p.id)));
  await search('');
}

async function search(keyword) {
  const orders = await api('GET', '/api/orders?keyword=' + encodeURIComponent(keyword));
  fillTable($('orders'), orders.map((o) => {
    const button = document.createElement('button');
    button.textContent = `查看 ${o.id}`;
    button.addEventListener('click', () => detail(o.id).catch((e) => say(e.message)));
    return [o.id, o.product, o.quantity, o.total, o.status, button];
  }));
}

async function detail(id) {
  const o = await api('GET', `/api/orders/${id}`);
  $('detail').hidden = false;
  $('detail-text').textContent =
    `訂單 ${o.id}：${o.product} × ${o.quantity}，${o.total} 元，${o.status}。`
    + `收件人 ${o.recipient.name}，電話 ${o.recipient.phone}，地址 ${o.recipient.address}`;
}

onSubmit($('login'), async (f) => { await api('POST', '/api/login', f); say('已登入'); await show(); });
onSubmit($('register'), async (f) => {
  await api('POST', '/api/register', { username: f.username, password: f.password, profile: profile(f) });
  say('註冊完成，請登入');
});
onSubmit($('order'), async (f) => {
  const { id } = await api('POST', '/api/orders',
    { productId: Number(f.productId), quantity: Number(f.quantity), recipient: profile(f) });
  say(`訂單 ${id} 已成立`);
  await search('');
});
onSubmit($('search'), (f) => search(f.keyword));
$('logout').addEventListener('click', async () => { await api('POST', '/api/logout'); location.reload(); });
show().catch((e) => say(e.message));
