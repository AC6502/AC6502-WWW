<script setup lang="ts">
import type { Build } from '~/utils/types'

const props = defineProps<{ build: Build }>()
const { page } = useContent()

// The full name in pieces, each word that gives the name its next letter starting with that letter on its own, so it
// can stand a little taller: All-in-one Computer Experience is A, C and E of ACE ('a' in Computer On a Backplane isn't).
const fullName = computed(() => {
  const letters = props.build.name.toUpperCase().split('')
  let next = 0
  return props.build.fullName.split(' ').map((word, i) => {
    const lead = next < letters.length && word[0]?.toUpperCase() === letters[next]
    if (lead) next++
    return { space: i > 0 ? ' ' : '', lead: lead ? word[0] : '', rest: lead ? word.slice(1) : word }
  })
})
</script>

<template>
  <section id="build" class="px-[5%] pt-12 pb-[72px]">
    <div class="mx-auto flex max-w-[1280px] flex-wrap items-center gap-12">
    <div class="min-w-0 flex-[1_1_380px]">
      <h2 class="display text-[clamp(80px,11vw,168px)]">{{ build.name }}</h2>
      <p class="display mt-1 text-[clamp(24px,2.6vw,34px)] text-neutral-600" :aria-label="build.fullName">
        <template v-for="(w, i) in fullName" :key="i">{{ w.space }}<span v-if="w.lead" class="text-[1.25em] leading-none text-neutral-800">{{ w.lead }}</span>{{ w.rest }}</template>
      </p>
      <p class="mt-3 text-2xl leading-[1.3] font-medium">{{ build.line }}</p>
      <p class="mt-4 text-neutral-700">{{ build.blurb }}</p>
      <div class="mt-7 flex flex-wrap gap-3">
        <a v-if="build.links.repo" :href="build.links.repo" class="btn btn-solid">{{ page.hero.buildIt }}</a>
        <a v-if="build.links.docs" :href="build.links.docs" class="btn">{{ page.hero.docs }}</a>
        <a v-if="build.emulation.emulator" href="#emulate" class="btn">{{ page.hero.emulate }}</a>
      </div>
      <p v-if="build.links.tindie" class="mt-[18px] text-[15px] text-neutral-600">
        {{ page.hero.tindieLead }} <a :href="build.links.tindie" class="underline hover:text-neutral-950">{{ page.hero.tindie }}</a>.
      </p>
    </div>
    <!-- The photo's frame is 5:4 on black, the owner's photos' shape and background: a long build's photo, or
         a render, is shown whole, and its black runs into the frame's with no edge. -->
    <figure class="m-0 min-w-0 flex-[1_1_520px]">
      <div class="aspect-[5/4] bg-neutral-950">
        <PicturePlaceholder
          :picture="build.photo"
          sizes="(min-width: 1100px) 690px, 90vw"
          eager
          dark
          box-class="h-full"
          img-class="block h-full w-full object-contain"
        />
      </div>
      <figcaption v-if="build.photo.file && build.photo.placeholder" class="mt-2 text-[13px] text-neutral-600">
        {{ build.photo.placeholder }}
      </figcaption>
    </figure>
    </div>
  </section>
</template>
