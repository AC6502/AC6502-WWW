// Arrow-key movement for a radio group or a tab list: one item in the tab
// order, the arrows move between items and choose as they go.
export function onRovingKey(event: KeyboardEvent, count: number, current: number, choose: (index: number) => void) {
  let next = current
  switch (event.key) {
    case 'ArrowRight':
    case 'ArrowDown':
      next = (current + 1) % count
      break
    case 'ArrowLeft':
    case 'ArrowUp':
      next = (current - 1 + count) % count
      break
    case 'Home':
      next = 0
      break
    case 'End':
      next = count - 1
      break
    case ' ':
      event.preventDefault()
      choose(current)
      return
    default:
      return
  }
  event.preventDefault()
  choose(next)
  const group = (event.currentTarget as HTMLElement).closest('[data-roving]')
  nextTick(() => (group?.querySelectorAll<HTMLElement>('[data-roving-item]')[next])?.focus())
}

export function prefersReducedMotion() {
  return import.meta.client && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}
