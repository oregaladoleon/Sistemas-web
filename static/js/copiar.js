document.addEventListener("click", async (e) => {
  const boton = e.target.closest("button.copiar");
  if (!boton) return;
  const codigo = boton.parentElement.querySelector("code").textContent;
  try {
    await navigator.clipboard.writeText(codigo);
    boton.textContent = "¡Copiado!";
  } catch {
    boton.textContent = "No se pudo copiar";
  }
  setTimeout(() => (boton.textContent = "Copiar"), 1500);
});
