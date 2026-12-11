async function sendAction(url, values) {
  const csrf = document.querySelector('#ajax-csrf input').value;
  const response = await fetch(url, {
    method: 'POST',
    headers: {'X-CSRFToken': csrf},
    body: new URLSearchParams(values),
    credentials: 'same-origin'
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const errors = data?.errors ? Object.values(data.errors).flat().join(' ') : '';
    throw new Error(data?.error || errors || `Не удалось выполнить действие (${response.status}). Обновите страницу и попробуйте снова.`);
  }
  return data;
}

function bindQuestionActions(root = document) {
  root.querySelectorAll('[data-vote-url]:not([data-bound])').forEach(widget => {
    widget.dataset.bound = 'true';
    const buttons = widget.querySelectorAll('button');
    buttons.forEach(button => button.addEventListener('click', async () => {
      buttons.forEach(item => item.disabled = true);
      try {
        const data = await sendAction(widget.dataset.voteUrl, {value: button.dataset.value});
        widget.querySelector('[data-rating]').textContent = data.rating;
        buttons.forEach(item => {
          const active = Number(item.dataset.value) === data.vote;
          item.classList.toggle('active', active);
          item.setAttribute('aria-pressed', String(active));
        });
      } catch (error) { alert(error.message); }
      finally { buttons.forEach(item => item.disabled = false); }
    }));
  });

  root.querySelectorAll('[data-correct-url]:not([data-bound])').forEach(input => {
    input.dataset.bound = 'true';
    input.addEventListener('change', async () => {
      const previous = !input.checked;
      const inputs = document.querySelectorAll('[data-correct-url]');
      inputs.forEach(item => item.disabled = true);
      try {
        const data = await sendAction(input.dataset.correctUrl, {
          answer_id: input.dataset.answerId, correct: String(input.checked)
        });
        if (data.correct) inputs.forEach(item => item.checked = false);
        input.checked = data.correct;
      } catch (error) { input.checked = previous; alert(error.message); }
      finally { inputs.forEach(item => item.disabled = false); }
    });
  });

}
bindQuestionActions();
