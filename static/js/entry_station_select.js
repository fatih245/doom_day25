document.addEventListener('DOMContentLoaded', () => {
  const stationInput = document.getElementById('station-input');
  const select = document.getElementById('station-select');
  if (!stationInput || !select) {
    return;
  }

  let lastRequestValue = '';

  stationInput.addEventListener('input', () => {
    lastRequestValue = stationInput.value.trim();
  });

  document.body.addEventListener('htmx:afterSwap', (event) => {
    if (
      !event.target ||
      event.target.id !== 'station-card' ||
      !select
    ) {
      return;
    }
    const optionsContainer = event.target.querySelector(
      '[data-station-options]'
    );
    if (optionsContainer && optionsContainer.innerHTML.trim().length) {
      select.innerHTML =
        '<option value=\"\">اختر المحطة</option>' +
        optionsContainer.innerHTML.trim();
      select.disabled = false;
    } else {
      select.innerHTML =
        '<option value=\"\">اختر مدرسة أولاً</option>';
      select.disabled = true;
    }
  });

  select.addEventListener('change', () => {
    const value = select.value.trim();
    if (!value) {
      return;
    }
    stationInput.value = value;
    lastRequestValue = value;
    const hidden = document.getElementById('list-add-station-code');
    if (hidden) {
      hidden.value = value;
    }
    const form = stationInput.closest('form');
    if (window.htmx && form) {
      const url = form.getAttribute('hx-get');
      window.htmx.ajax('GET', url, {
        target: '#station-card',
        values: { station_code: value },
      });
    } else {
      stationInput.dispatchEvent(new Event('change', { bubbles: true }));
    }
  });
});
