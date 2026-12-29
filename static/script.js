document.querySelectorAll("form[data-confirm]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!confirm(form.dataset.confirm)) event.preventDefault();
  });
});

const button = document.getElementById("notify");
if (button && "Notification" in window) {
  button.addEventListener("click", async () => {
    const result = await Notification.requestPermission();
    button.textContent = result === "granted" ? "Reminders are on" : "Reminders are blocked";
  });
  if (Notification.permission === "granted") button.textContent = "Reminders are on";

  // Checks often, notifies once per dose. The page must stay open.
  const sent = new Set();
  setInterval(() => {
    const now = new Date().toTimeString().slice(0, 5);
    document.querySelectorAll("li.upcoming, li.due").forEach((dose) => {
      const key = dose.dataset.time + dose.dataset.label;
      if (dose.dataset.time === now && !sent.has(key) && Notification.permission === "granted") {
        new Notification("Time for your medicine", { body: dose.dataset.label });
        sent.add(key);
      }
    });
  }, 15000);
}
