<script setup lang="ts">
import type { Build } from '~/utils/types'

// Numbered points over the machine; each opens its stop beside the picture,
// one at a time. A tab list: the arrows move between points.
const props = defineProps<{ build: Build; stop: number }>()
const emit = defineEmits<{ choose: [index: number] }>()
const { page } = useContent()
const stops = computed(() => props.build.tour.stops)
</script>

<template>
  <section id="tour" class="bg-neutral-950 px-[5%] py-20 text-white">
    <div class="mx-auto max-w-[1280px]">
      <h2 class="display text-[clamp(52px,9vw,72px)]">{{ page.tour.title }}</h2>
      <p class="mt-2 mb-8 max-w-[620px] text-neutral-400">{{ fill(page.tour.intro, { name: build.name }) }}</p>
      <div class="flex flex-wrap items-start gap-10">
        <div class="relative min-w-0 flex-[1_1_620px]">
          <PicturePlaceholder
            :picture="build.tour.image"
            dark
            box-class="aspect-[4/3] max-sm:items-start"
            sizes="(min-width: 1100px) 760px, 90vw"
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
              class="pointer-events-auto absolute -mt-[22px] -ml-[22px] size-11 cursor-pointer rounded-full border-2 border-white pt-0.5 font-display text-[22px] focus-visible:outline-white"
              :class="i === stop ? 'bg-white text-neutral-950' : 'bg-neutral-950 text-white hover:bg-neutral-700'"
              :style="{ left: `${s.x}%`, top: `${s.y}%` }"
              @click="emit('choose', i)"
              @keydown="onRovingKey($event, stops.length, stop, (n) => emit('choose', n))"
            >{{ i + 1 }}</button>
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
