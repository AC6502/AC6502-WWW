<script setup lang="ts">
import type { Build } from '~/utils/types'

// Numbered points over the machine; each opens its stop beside the picture,
// one at a time. A tab list: the arrows move between points.
const props = defineProps<{ build: Build; stop: number }>()
const emit = defineEmits<{ choose: [index: number] }>()
const { page } = useContent()
const stops = computed(() => props.build.tour.stops)

// On a phone the picture is cropped to the machine (the tour's box) and runs the screen's full width, so the points,
// smaller there too, don't overlap. The crop keeps the picture's shape: the box's own proportions for the frame, and
// the picture scaled and moved inside it.
const crop = computed(() => {
  const { image, box } = props.build.tour
  if (!box || !image.width || !image.height) return {}
  const [x0, y0, x1, y1] = box
  const w = x1 - x0, h = y1 - y0
  return {
    '--crop-ratio': `${(w * image.width).toFixed(1)} / ${(h * image.height).toFixed(1)}`,
    '--crop-w': `${(100 / w).toFixed(3)}%`,
    '--crop-h': `${(100 / h).toFixed(3)}%`,
    '--crop-x': `${(-100 * x0 / w).toFixed(3)}%`,
    '--crop-y': `${(-100 * y0 / h).toFixed(3)}%`,
  }
})
</script>

<template>
  <section id="tour" class="bg-neutral-950 px-[5%] py-20 text-white">
    <div class="mx-auto max-w-[1280px]">
      <h2 class="display text-[clamp(52px,9vw,72px)]">{{ page.tour.title }}</h2>
      <p class="mt-2 mb-8 max-w-[620px] text-neutral-400">{{ fill(page.tour.intro, { name: build.name }) }}</p>
      <div class="flex flex-wrap items-start gap-10">
        <div class="tour-frame relative min-w-0 flex-[1_1_620px] max-sm:-mx-[5vw]" :style="crop">
        <div class="tour-zoom relative">
          <PicturePlaceholder
            :picture="build.tour.image"
            dark
            box-class="aspect-[4/3] max-sm:items-start"
            sizes="(min-width: 1100px) 760px, (max-width: 639px) 170vw, 90vw"
          />
          <div
            role="tablist"
            :aria-label="fill(page.tour.stopsLabel, { name: build.name })"
            data-roving
            class="pointer-events-none absolute inset-0"
          >
            <button
              v-for="(s, i) in stops"
              :id="`tour-tab-${i}`"
              :key="i"
              type="button"
              role="tab"
              :aria-selected="i === stop ? 'true' : 'false'"
              :aria-controls="`tour-panel-${i}`"
              :aria-label="s.title"
              :tabindex="i === stop ? 0 : -1"
              data-roving-item
              class="pointer-events-auto absolute -mt-[22px] -ml-[22px] size-11 cursor-pointer rounded-full border-2 border-white pt-0.5 font-display text-[22px] focus-visible:outline-white max-sm:-mt-4 max-sm:-ml-4 max-sm:size-8 max-sm:text-[17px]"
              :class="i === stop ? 'bg-white text-neutral-950' : 'bg-neutral-950 text-white hover:bg-neutral-700'"
              :style="{ left: `${s.x}%`, top: `${s.y}%` }"
              @click="emit('choose', i)"
              @keydown="onRovingKey($event, stops.length, stop, (n) => emit('choose', n))"
            >{{ i + 1 }}</button>
          </div>
        </div>
        </div>
        <div class="min-w-0 flex-[1_1_300px] border-t-2 border-white pt-5">
          <div
            v-for="(s, i) in stops"
            :id="`tour-panel-${i}`"
            :key="i"
            role="tabpanel"
            :aria-labelledby="`tour-tab-${i}`"
            :hidden="i !== stop"
            class="tour-panel"
          >
            <p class="display text-[22px] text-neutral-400">{{ fill(page.tour.stopOf, { n: i + 1, total: stops.length }) }}</p>
            <h3 class="display mt-1.5 text-5xl">{{ s.title }}</h3>
            <p class="mt-3 text-neutral-300">{{ s.text }}</p>
            <PicturePlaceholder :picture="s.closeup" dark box-class="mt-5 h-[180px]" img-class="mt-5 block h-auto w-full" sizes="(min-width: 1100px) 420px, 90vw" />
          </div>
          <p v-if="page.tour.note" class="mt-3 text-[13px] text-neutral-400">{{ page.tour.note }}</p>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
@media (max-width: 639.98px) {
  .tour-frame { aspect-ratio: var(--crop-ratio, 4 / 3); overflow: hidden; }
  .tour-zoom { position: absolute; width: var(--crop-w, 100%); height: var(--crop-h, 100%); left: var(--crop-x, 0); top: var(--crop-y, 0); }
}
</style>
