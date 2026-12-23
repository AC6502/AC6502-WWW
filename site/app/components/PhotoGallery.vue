<script setup lang="ts">
// The photos, in a row that scrolls sideways; each opens larger over the page. The row is the same for every build, so
// it takes none: switching builds leaves it where the reader scrolled it. A thumbnail is a link to the larger photo, so
// it also works with no script.
const { page, photos } = useContent()
const image = useImage()

const row = ref<HTMLElement>()
const dialog = ref<HTMLDialogElement>()
/** The photo that is open, or was last. */
const at = ref(0)
/** The one thumbnail in the tab order. */
const focused = ref(0)
const open = ref(false)
const mounted = ref(false)
const photo = computed(() => photos[at.value]!)

const atStart = ref(true)
const atEnd = ref(false)
function measure() {
  const el = row.value
  if (!el) return
  atStart.value = el.scrollLeft <= 1
  atEnd.value = el.scrollLeft + el.clientWidth >= el.scrollWidth - 1
}
function scroll(direction: number) {
  const el = row.value
  el?.scrollBy({ left: direction * el.clientWidth * 0.8, behavior: prefersReducedMotion() ? 'auto' : 'smooth' })
}

function show(index: number) {
  at.value = index
  focused.value = index
  open.value = true
  // once its buttons are there, so that one of them takes the focus and not the whole dialog
  nextTick(() => { if (!dialog.value?.open) dialog.value?.showModal() })
}
function step(by: number) {
  show((at.value + by + photos.length) % photos.length)
}
/** Back to the page, on the thumbnail of the photo that was open. */
function closed() {
  open.value = false
  nextTick(() => row.value?.querySelectorAll<HTMLElement>('[data-roving-item]')[at.value]?.focus())
}
function onLink(event: MouseEvent, index: number) {
  // a new tab or window, asked for with a key: leave it to the browser
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
  event.preventDefault()
  show(index)
}

onMounted(() => {
  mounted.value = true
  measure()
  window.addEventListener('resize', measure)
})
onBeforeUnmount(() => window.removeEventListener('resize', measure))
</script>

<template>
  <div class="mx-auto mt-12 max-w-[1280px]">
    <div class="flex items-stretch gap-2">
      <button
        v-if="mounted"
        type="button"
        class="gallery-arrow"
        :aria-label="page.gallery.back"
        :disabled="atStart"
        @click="scroll(-1)"
      >‹</button>
      <div
        ref="row"
        role="toolbar"
        :aria-label="page.gallery.label"
        data-roving
        class="gallery-row flex min-w-0 flex-1 gap-2 overflow-x-auto p-1.5 max-sm:-mx-1.5"
        @scroll.passive="measure"
      >
        <a
          v-for="(p, i) in photos"
          :key="p.id"
          :href="image(p.image).src"
          :aria-label="p.title"
          aria-haspopup="dialog"
          :tabindex="mounted && i !== focused ? -1 : 0"
          data-roving-item
          class="block size-24 shrink-0 bg-neutral-950 hover:opacity-80 focus-visible:outline-offset-1 sm:size-32"
          @click="onLink($event, i)"
          @focus="focused = i"
          @keydown.space.prevent="show(i)"
          @keydown="$event.key !== ' ' && onRovingKey($event, photos.length, i, (n) => (focused = n))"
        >
          <PicturePlaceholder :picture="p.thumb" sizes="(min-width: 640px) 128px, 96px" img-class="block size-full object-cover" />
        </a>
      </div>
      <button
        v-if="mounted"
        type="button"
        class="gallery-arrow"
        :aria-label="page.gallery.forward"
        :disabled="atEnd"
        @click="scroll(1)"
      >›</button>
    </div>

    <!-- A click on the dialog itself is one outside its contents: on the backdrop. -->
    <dialog
      ref="dialog"
      aria-labelledby="gallery-title"
      class="gallery-dialog m-auto h-[min(920px,94dvh)] max-h-none w-[min(1200px,94vw)] max-w-none bg-neutral-950 text-white"
      @close="closed"
      @click.self="dialog?.close()"
      @keydown.left.prevent="step(-1)"
      @keydown.right.prevent="step(1)"
    >
      <div v-if="open" class="flex h-full flex-col">
        <div class="min-h-0 flex-1">
          <PicturePlaceholder
            :key="photo.id"
            :picture="photo.image"
            sizes="(min-width: 1277px) 1200px, 94vw"
            eager
            img-class="block size-full object-contain"
          />
        </div>
        <div class="flex shrink-0 flex-wrap items-end justify-between gap-x-10 gap-y-4 p-5 sm:p-6">
          <div class="min-w-0 flex-[1_1_420px] sm:min-h-[116px]" aria-live="polite">
            <h3 id="gallery-title" class="display text-[34px]">{{ photo.title }}</h3>
            <p class="mt-1 text-[15px] text-neutral-400">{{ photo.date }}</p>
            <p class="mt-2 max-w-[680px] text-neutral-300">{{ photo.text }}</p>
          </div>
          <div class="flex gap-2">
            <button type="button" class="btn btn-ghost btn-sm" @click="step(-1)">{{ page.gallery.previous }}</button>
            <button type="button" class="btn btn-ghost btn-sm" @click="step(1)">{{ page.gallery.next }}</button>
            <button type="button" class="btn btn-light btn-sm" autofocus @click="dialog?.close()">{{ page.gallery.close }}</button>
          </div>
        </div>
      </div>
    </dialog>
  </div>
</template>

<style scoped>
.gallery-row { scrollbar-width: thin; scrollbar-color: var(--color-neutral-400) transparent; }
.gallery-dialog::backdrop { background: rgb(0 0 0 / 0.75); }
/* The arrows are for a mouse: a finger swipes the row, and the keyboard's arrows move along it. */
.gallery-arrow { display: none; }
@media (hover: hover) and (pointer: fine) {
  .gallery-arrow {
    display: block;
    flex: none;
    width: 36px;
    margin-block: 6px;
    border: 2px solid var(--color-neutral-950);
    font-size: 26px;
    line-height: 1;
    cursor: pointer;
  }
  .gallery-arrow:hover:not(:disabled) { background: var(--color-neutral-950); color: #fff; }
  .gallery-arrow:disabled { opacity: 0.25; cursor: default; }
}
</style>

<style>
/* The page stays put under an open photo. */
html:has(.gallery-dialog[open]) { overflow: hidden; }
</style>
