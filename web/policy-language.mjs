try {
  localStorage.setItem('ci-language', document.documentElement.lang);
} catch {
  // The locale remains encoded in the current route when storage is unavailable.
}
