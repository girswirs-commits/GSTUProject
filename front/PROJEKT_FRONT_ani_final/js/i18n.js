import {translations} from './translations.js';
const languages = ['ru', 'en', 'be', 'fr'];
let language = 'ru';
try { const saved = localStorage.getItem('selectedLanguage'); if (languages.includes(saved)) language = saved; } catch {}
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const currentLanguage = () => language;
export function t(key, params = {}) {
  const text = translations[key]?.[languages.indexOf(language)] || key;
  return text.replace(/\{(\w+)\}/g, (match, name) => params[name] ?? match);
}
export function tr(key, params = {}) {
  return `<span data-i18n="${esc(key)}" data-i18n-params="${esc(JSON.stringify(params))}">${esc(t(key, params))}</span>`;
}
export function setText(element, key, params = {}) {
  element.dataset.i18n = key; element.dataset.i18nParams = JSON.stringify(params);
  element.textContent = t(key, params);
}
export function rawText(element, value) {
  delete element.dataset.i18n; delete element.dataset.i18nParams; element.textContent = value;
}
export function translatePage(root = document) {
  const elements = root.matches?.('[data-i18n], [data-i18n-placeholder], [data-i18n-label], [data-i18n-date]') ? [root] : [];
  elements.push(...(root.querySelectorAll?.('[data-i18n], [data-i18n-placeholder], [data-i18n-label], [data-i18n-date]') || []));
  for (const el of elements) {
    if (el.dataset.i18n) {
      let params = {}; try { params = JSON.parse(el.dataset.i18nParams || '{}'); } catch {}
      const value = t(el.dataset.i18n, params);
      if (el.textContent !== value) el.textContent = value;
    }
    if (el.hasAttribute('data-i18n-date')) { const value=new Date(el.dateTime).toLocaleString(language); if(el.textContent!==value)el.textContent=value; }
    if (el.dataset.i18nPlaceholder) el.placeholder = t(el.dataset.i18nPlaceholder);
    if (el.dataset.i18nLabel) el.setAttribute('aria-label', t(el.dataset.i18nLabel));
  }
}
export function selectLanguage(value) {
  if (!languages.includes(value)) return;
  language = value;
  document.documentElement.lang = value;
  try { localStorage.setItem('selectedLanguage', value); } catch {}
  translatePage();
  const currentFlag = document.getElementById('currentFlagImg');
  const option = document.querySelector(`.lang-option[data-lang="${value}"] .flag`);
  if (currentFlag && option) { currentFlag.src = option.src; currentFlag.alt = value.toUpperCase(); }
  document.dispatchEvent(new CustomEvent('languagechange', {detail:value}));
}
export function initLanguage() {
  const button = document.getElementById('currentLangBtn'), menu = document.getElementById('langMenu');
  if (button && menu) {
    const close = () => { menu.classList.remove('show'); button.setAttribute('aria-expanded','false'); };
    button.onclick = () => { const open = !menu.classList.contains('show'); menu.classList.toggle('show',open); button.setAttribute('aria-expanded', String(open)); };
    document.querySelectorAll('.lang-option').forEach(option => option.onclick = () => { selectLanguage(option.dataset.lang); close(); button.focus(); });
    document.addEventListener('click', event => { if (!event.target.closest('#languageDropdown')) close(); });
    document.addEventListener('keydown', event => { if (event.key === 'Escape' && menu.classList.contains('show')) { close(); button.focus(); } });
  }
  selectLanguage(language);
  new MutationObserver(records => {
    for (const record of records) for (const node of record.addedNodes) if (node.nodeType === 1) translatePage(node);
  }).observe(document.body, {childList:true, subtree:true});
}
