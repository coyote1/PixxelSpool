// "Preview" of the pairing in the news: the real card (paircard.js) with a reader and a clock that are not there. One tap each, nothing is paired.
function openDemoPair() {
  const end = demoStage(); if (end && !pairCard.example(end)) end();
}
(window.NEWS_DEMOS ||= {}).pair = openDemoPair;
