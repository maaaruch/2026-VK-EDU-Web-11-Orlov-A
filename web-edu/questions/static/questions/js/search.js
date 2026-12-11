const searchInput = document.getElementById('search');
const results = document.getElementById('search-results');
let searchTimer;
let searchController;
let searchVersion = 0;

async function searchQuestions() {
  const version = ++searchVersion;
  searchController?.abort();
  const query = searchInput.value.trim();
  results.replaceChildren();
  results.hidden = true;
  if (query.length < 2) return;
  searchController = new AbortController();
  try {
    const response = await fetch(`${searchInput.dataset.url}?q=${encodeURIComponent(query)}`, {signal: searchController.signal});
    if (!response.ok) throw new Error('Поиск недоступен. Попробуйте ещё раз.');
    const data = await response.json();
    if (version !== searchVersion) return;
    for (const item of data.results) {
      const link = document.createElement('a');
      link.className = 'list-group-item list-group-item-action';
      link.href = item.url;
      link.textContent = item.title;
      results.append(link);
    }
    if (!data.results.length) results.textContent = 'Ничего не найдено.';
    results.hidden = false;
  } catch (error) {
    if (error.name !== 'AbortError' && version === searchVersion) {
      results.textContent = error.message;
      results.hidden = false;
    }
  }
}
searchInput.addEventListener('input', () => {
  clearTimeout(searchTimer);
  searchVersion++;
  searchController?.abort();
  results.hidden = true;
  searchTimer = setTimeout(searchQuestions, 350);
});
document.getElementById('search-button').addEventListener('click', () => {
  clearTimeout(searchTimer);
  searchQuestions();
});
searchInput.addEventListener('keydown', event => {
  if (event.key === 'Enter') { event.preventDefault(); clearTimeout(searchTimer); searchQuestions(); }
  if (event.key === 'Escape') { searchVersion++; clearTimeout(searchTimer); searchController?.abort(); results.hidden = true; }
});
document.addEventListener('click', event => {
  if (!event.target.closest('.header-search')) { searchVersion++; clearTimeout(searchTimer); searchController?.abort(); results.hidden = true; }
});
