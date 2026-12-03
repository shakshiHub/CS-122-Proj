// search.js: updates the listings as you type in the search bar (no page reload)

const searchInput = document.querySelector(".search-bar input[name='q']");
const filtersForm = document.querySelector(".filters form");
let typingTimer;

searchInput.addEventListener("input", () => {
  // wait until the user stops typing for 300ms, aka dont search on every key
  clearTimeout(typingTimer);
  typingTimer = setTimeout(updateResults, 300);
});

async function updateResults() {

  filtersForm.querySelector("input[name='q']").value = searchInput.value;

  // build the same URL the forms would, e.g. /?q=lamp&category=Furniture
  const params = new URLSearchParams(new FormData(filtersForm));
  const url = "/?" + params.toString();

  // ask flask for the page, then swap in just the new results section
  const response = await fetch(url);
  const html = await response.text();
  const newPage = new DOMParser().parseFromString(html, "text/html");
  document.querySelector(".results").replaceWith(newPage.querySelector(".results"));

  // update the address bar so refresh/back still show the same results
  history.replaceState(null, "", url);
}