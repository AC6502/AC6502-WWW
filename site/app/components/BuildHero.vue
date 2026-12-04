<script setup lang="ts">
import type { Build } from '~/utils/types'

defineProps<{ build: Build }>()
const { page } = useContent()
</script>

<template>
  <section id="build" class="px-[5%] pt-12 pb-[72px]">
    <div class="mx-auto flex max-w-[1280px] flex-wrap items-center gap-12">
    <div class="min-w-0 flex-[1_1_380px]">
      <h2 class="display text-[clamp(80px,11vw,168px)]">{{ build.name }}</h2>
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
    <figure class="m-0 min-w-0 flex-[1_1_520px]">
      <PicturePlaceholder :picture="build.photo" sizes="(min-width: 1100px) 640px, 90vw" eager box-class="aspect-[4/3]" />
      <figcaption v-if="build.photo.file && build.photo.placeholder" class="mt-2 text-[13px] text-neutral-600">
        {{ build.photo.placeholder }}
      </figcaption>
    </figure>
    </div>
  </section>
</template>
