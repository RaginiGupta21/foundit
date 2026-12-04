/* Runs in <head> before first paint: applies the saved (or system) theme so there is no flash. */
(function () {
  var t = null;
  try { t = localStorage.getItem("foundit.theme"); } catch (e) {}
  if (!t) t = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", t);
})();
