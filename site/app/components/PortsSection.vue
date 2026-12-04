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
    <PicturePlaceholder :picture="build.ports.diagram" box-class="mt-6 h-[260px]" img-class="mt-6 block h-auto w-full" sizes="(min-width: 1360px) 1280px, 90vw" />
    </div>
  </section>
</template>
