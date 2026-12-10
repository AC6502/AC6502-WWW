<script setup lang="ts">
import type { Build } from '~/utils/types'

defineProps<{ build: Build }>()
const { page } = useContent()
</script>

<template>
  <section id="ports" class="px-[5%] py-20">
    <div class="mx-auto max-w-[1280px]">
    <h2 class="display text-[clamp(52px,9vw,72px)]">{{ page.ports.title }}</h2>
    <p class="mt-2 mb-8 max-w-[620px] text-neutral-700">{{ fill(page.ports.intro, { name: build.name }) }}</p>
    <ul class="grid grid-cols-[repeat(auto-fit,minmax(240px,1fr))] gap-4">
      <li v-for="port in build.ports.items" :key="port.name" class="border-2 border-neutral-950 p-5">
        <h3 class="display text-[30px]">{{ port.name }}</h3>
        <p class="mt-2 text-base text-neutral-700">{{ port.text }}</p>
      </li>
    </ul>
    <!-- On a phone the drawing keeps its own size, where its names are readable, in a strip that runs to the screen's
         edges and swipes sideways; on a wider screen it fits the column. -->
    <div class="mt-10 max-sm:-mx-[5vw] max-sm:overflow-x-auto">
      <div class="max-sm:w-max max-sm:px-[5vw]">
        <PicturePlaceholder :picture="build.ports.diagram" box-class="h-[260px]" img-class="mx-auto block h-auto max-w-full max-sm:max-w-none" />
      </div>
    </div>
    </div>
  </section>
</template>
