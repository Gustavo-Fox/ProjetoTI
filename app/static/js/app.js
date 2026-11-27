// Pede confirmação em formulários/botões marcados com data-confirm="mensagem".
document.addEventListener("submit", function (e) {
  var msg = (e.submitter && e.submitter.dataset.confirm) || e.target.dataset.confirm;
  if (msg && !confirm(msg)) e.preventDefault();
});

// Filtro ao digitar: <input data-filtrar=".seletor-dos-itens">
document.querySelectorAll("[data-filtrar]").forEach(function (inp) {
  inp.addEventListener("input", function () {
    var t = inp.value.toLowerCase();
    document.querySelectorAll(inp.dataset.filtrar).forEach(function (el) {
      el.hidden = !el.textContent.toLowerCase().includes(t);
    });
  });
});
