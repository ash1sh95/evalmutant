reports.push(data.amount, data.comparison);
const labels = ['Route only', 'Amount', 'Exact JSON'];
const rules = [
  'Check tool names only. A $125.01 refund passes even though the customer should receive $125.00.',
  'Check tool names and the amount in cents. This catches the extra cent but still accepts the wrong order ID.',
  'Compare every field. This catches all nine edits, but can reject valid alternatives in less rigid tasks.'
];
function syncCube(row) {
  const image = document.querySelector('.illustration');
  const caught = row?.status === 'caught';
  image.classList.toggle('aligned', caught);
  image.setAttribute('aria-label', !row ? 'ASCII cube' : caught ?
    'Orange block in place: selected edit caught' : 'Orange block out of place: selected edit missed');
  text('explanation', rules[mode]);
}
$('install-link').onclick = () => { $('install').open = true };
if(location.hash === '#install') $('install').open = true;
$('copy-command').onclick = async function () {
  try {
    await navigator.clipboard.writeText($('commands').textContent);
    this.textContent = 'Copied';
  } catch {
    getSelection().selectAllChildren($('commands'));
    this.textContent = 'Commands selected. Copy manually';
  }
  setTimeout(() => { this.textContent = 'Copy commands' }, 3500);
};
