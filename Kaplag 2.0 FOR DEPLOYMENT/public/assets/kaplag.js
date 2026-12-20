document.querySelectorAll('.reveal').forEach(button => {
  button.hidden = false;
  button.addEventListener('click', () => {
    const field = button.previousElementSibling;
    const show = field.type === 'password';
    field.type = show ? 'text' : 'password';
    button.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
    button.setAttribute('aria-pressed', String(show));
  });
});

document.querySelectorAll('form[data-confirm]').forEach(form => {
  form.addEventListener('submit', event => {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  });
});

document.querySelectorAll('.photo img').forEach(img => {
  const fallback = () => img.hidden = true;
  img.addEventListener('error', fallback);
  if (img.complete && !img.naturalWidth) fallback();
});

const upload = document.querySelector('input[name=image]');
const preview = document.querySelector('#preview');
if (upload && preview) {
  upload.addEventListener('change', () => {
    if (preview.src) URL.revokeObjectURL(preview.src);
    const file = upload.files[0];
    const large = file && file.size > 3 * 1024 * 1024;
    upload.setCustomValidity(large ? 'Choose a photo up to 3 MB.' : '');
    preview.hidden = !file || large;
    if (large) upload.reportValidity();
    if (!preview.hidden) preview.src = URL.createObjectURL(file);
  });
}
