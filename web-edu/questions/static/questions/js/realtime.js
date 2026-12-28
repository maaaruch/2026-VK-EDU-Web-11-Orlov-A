const realtime = JSON.parse(document.getElementById('realtime-config').textContent);
const answerList = document.getElementById('answer-list');
const receivedAnswers = new Set();
const centrifuge = new Centrifuge(realtime.url, {
  token: realtime.token,
  getToken: async () => {
    const response = await fetch(realtime.tokenUrl);
    if (!response.ok) throw new Error('Не удалось обновить соединение.');
    return (await response.json()).token;
  }
});
const subscription = centrifuge.newSubscription(realtime.channel);
let updates = Promise.resolve();
async function displayAnswer(answerId) {
  if (receivedAnswers.has(answerId) || document.getElementById(`answer-${answerId}`)) return;
  if (realtime.page !== 1) {
    receivedAnswers.add(answerId);
    alert('Появился новый ответ. Откройте первую страницу ответов.');
    return;
  }
  const url = realtime.answerUrl.replace('/answer/0/', `/answer/${answerId}/`);
  const response = await fetch(url);
  if (!response.ok) throw new Error('Не удалось загрузить новый ответ. Обновите страницу.');
  const data = await response.json();
  document.getElementById('empty-answers')?.remove();
  answerList.insertAdjacentHTML('afterbegin', data.html);
  while (answerList.querySelectorAll('article').length > realtime.pageSize) answerList.lastElementChild.remove();
  document.getElementById('answer-pagination').innerHTML = data.pagination;
  document.querySelectorAll('[data-answer-count]').forEach(item => item.textContent = data.count);
  bindQuestionActions(answerList);
  receivedAnswers.add(answerId);
}
subscription.on('publication', context => {
  updates = updates.then(() => displayAnswer(context.data.answer_id)).catch(error => alert(error.message));
});
subscription.subscribe();
centrifuge.connect();
