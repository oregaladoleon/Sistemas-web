(function () {
  const datos = document.getElementById("datos-tarjetas");
  if (!datos) return;
  let tarjetas = JSON.parse(datos.textContent);
  let i = 0;
  let girada = false;

  const tarjeta = document.getElementById("fc-tarjeta");
  const texto = document.getElementById("fc-texto");
  const contador = document.getElementById("fc-contador");

  function pintar() {
    const t = tarjetas[i];
    girada = false;
    tarjeta.classList.remove("girada");
    texto.textContent = t.termino;
    contador.textContent = `Tarjeta ${i + 1} de ${tarjetas.length} · Tema ${t.tema}`;
  }

  function girar() {
    girada = !girada;
    tarjeta.classList.toggle("girada", girada);
    // La definición viene como HTML generado en el servidor desde Markdown de confianza
    if (girada) texto.innerHTML = tarjetas[i].definicion;
    else texto.textContent = tarjetas[i].termino;
  }

  function mover(delta) {
    i = (i + delta + tarjetas.length) % tarjetas.length;
    pintar();
  }

  tarjeta.addEventListener("click", girar);
  document.getElementById("fc-siguiente").addEventListener("click", () => mover(1));
  document.getElementById("fc-anterior").addEventListener("click", () => mover(-1));
  document.getElementById("fc-barajar").addEventListener("click", () => {
    // Fisher–Yates
    for (let j = tarjetas.length - 1; j > 0; j--) {
      const k = Math.floor(Math.random() * (j + 1));
      [tarjetas[j], tarjetas[k]] = [tarjetas[k], tarjetas[j]];
    }
    i = 0;
    pintar();
  });
  document.addEventListener("keydown", (e) => {
    if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;
    if (e.key === "ArrowRight") mover(1);
    if (e.key === "ArrowLeft") mover(-1);
    if (e.key === " " && e.target !== tarjeta) { e.preventDefault(); girar(); }
  });
  pintar();
})();
