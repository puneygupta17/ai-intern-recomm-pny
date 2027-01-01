/** Used after changing the page of a long list. 'instant' overrides the smooth scrolling set on <html>. */
export function scrollToTop() {
  window.scrollTo({ top: 0, behavior: 'instant' })
}
