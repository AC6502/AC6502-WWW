<script setup lang="ts">
import type { Build } from '~/utils/types'

// The software menu, the screen and the downloads. Nothing is fetched from
// the emulator until Power on; then the build's emulator is framed with the
// chosen program's parameters (each emulator's docs/EMBEDDING.md).
const props = defineProps<{ build: Build; choice: number; powered: boolean }>()
const emit = defineEmits<{ choose: [index: number]; power: [on: boolean] }>()
const { page, emulators, software, release } = useContent()
const text = page.emulation

const emulator = computed(() => emulators[props.build.emulation.emulator])
const choices = computed(() =>
  props.build.emulation.software
    .filter((c) => software[c.id])
    .map((c) => ({ ...c, ...software[c.id]! })),
)
const current = computed(() => choices.value[props.choice])
const loadable = computed(() => !!emulator.value && (!current.value || current.value.params !== null))

const frameSrc = computed(() => {
  if (!emulator.value) return ''
  const url = new URL(emulator.value.embed)
  const params = { ...emulator.value.params, ...props.build.emulation.params, ...(current.value?.params ?? {}) }
  for (const [key, value] of Object.entries(params)) url.searchParams.set(key, value)
  return url.href
})
const frameTitle = computed(() =>
  fill(text.frameTitle, { software: current.value?.name ?? props.build.name, app: emulator.value?.name ?? '' }),
)

const webUrl = computed(() => {
  if (!emulator.value) return ''
  const url = new URL(emulator.value.web)
  for (const [key, value] of Object.entries(props.build.emulation.params)) url.searchParams.set(key, value)
  return url.href
})
const download = computed(() => (emulator.value ? release(props.build.emulation.emulator) : null))
const noteParts = computed(() => text.downloadNote.split('{deb}'))

// The frame takes the keyboard once it has loaded: the reader asked for it.
const frame = ref<HTMLIFrameElement | null>(null)
function focusFrame() {
  frame.value?.focus()
}
</script>

<template>
  <section id="emulate" class="px-[5%] py-20">
    <div class="mx-auto max-w-[1280px]">
    <h2 class="display text-[clamp(52px,9vw,72px)]">{{ text.title }}</h2>
    <p class="mt-2 mb-8 max-w-[680px] text-neutral-700">{{ text.intro }}</p>
    <div class="flex flex-wrap items-start gap-8">
      <div class="flex min-w-0 flex-[1_1_260px] flex-col gap-2">
        <h3 :id="`software-${build.id}`" class="display text-2xl text-neutral-600">{{ fill(text.menuTitle, { name: build.name }) }}</h3>
        <div
          v-if="choices.length"
          role="radiogroup"
          :aria-label="fill(text.menuLabel, { name: build.name })"
          data-roving
          class="flex flex-col gap-2"
        >
          <button
            v-for="(c, i) in choices"
            :key="c.id"
            type="button"
            role="radio"
            :aria-checked="i === choice ? 'true' : 'false'"
            :tabindex="i === choice ? 0 : -1"
            data-roving-item
            class="min-h-[44px] cursor-pointer border-2 border-neutral-950 px-4 py-3 text-left"
            :class="i === choice ? 'bg-neutral-950 text-white' : 'bg-white text-neutral-950 hover:bg-neutral-100'"
            @click="emit('choose', i)"
            @keydown="onRovingKey($event, choices.length, choice, (n) => emit('choose', n))"
          >
            <span class="display block pt-0.5 text-[26px]">{{ c.name }}</span>
            <span class="mt-0.5 block text-sm leading-[1.4]">{{ c.kind }} · {{ c.line }}</span>
          </button>
        </div>
        <p v-else-if="build.emulation.note" class="text-[15px] text-neutral-600">{{ build.emulation.note }}</p>
      </div>

      <div class="min-w-0 flex-[999_1_560px]">
        <div class="relative aspect-[4/3] bg-neutral-950" :class="powered ? 'max-sm:aspect-[4/5]' : ''">
          <iframe
            v-if="powered && loadable"
            ref="frame"
            :key="frameSrc"
            :src="frameSrc"
            :title="frameTitle"
            class="absolute inset-0 size-full border-0"
            allow="autoplay; gamepad; fullscreen"
            allowfullscreen
            @load="focusFrame"
          />
          <div v-else class="flex size-full flex-col items-center justify-center gap-4 p-6 text-center text-neutral-400">
            <p class="display text-[40px] text-white">{{ current?.name ?? fill(text.emptyScreen, { name: build.name }) }}</p>
            <template v-if="loadable">
              <button type="button" class="btn btn-light" @click="emit('power', true)">{{ text.powerOn }}</button>
              <p class="text-[13px]">{{ text.powerNote }}</p>
            </template>
            <p v-else-if="current?.unavailable" class="max-w-[420px] text-[15px] text-neutral-300">{{ current.unavailable }}</p>
          </div>
        </div>
        <div class="mt-2.5 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
          <p class="text-[15px] text-neutral-600">{{ build.emulation.caption }}</p>
          <button
            v-if="powered && loadable"
            type="button"
            class="cursor-pointer text-[15px] text-neutral-700 underline hover:text-neutral-950"
            @click="emit('power', false)"
          >{{ text.powerOff }}</button>
        </div>

        <div v-if="emulator && download" class="mt-7 border-t-2 border-neutral-950 pt-5">
          <h3 class="display text-[30px]">{{ fill(text.download, { app: emulator.name }) }}</h3>
          <p class="mt-1 mb-3.5 text-[15px] text-neutral-700">{{ text.downloadIntro }}</p>
          <div class="flex flex-wrap gap-2.5">
            <a :href="download.mac" class="btn btn-solid">{{ text.buttons.mac }}</a>
            <a :href="download.windows" class="btn">{{ text.buttons.windows }}</a>
            <a :href="download.linux" class="btn">{{ text.buttons.linux }}</a>
            <a :href="webUrl" class="btn">{{ text.buttons.web }}</a>
          </div>
          <p class="mt-2.5 text-[13px] text-neutral-600">
            {{ noteParts[0] }}<a :href="download.deb" class="underline hover:text-neutral-950">{{ text.deb }}</a>{{ noteParts[1] }}
            <template v-if="download.version"> {{ fill(text.version, { version: download.version }) }}</template>
          </p>
        </div>
      </div>
    </div>
    </div>
  </section>
</template>
