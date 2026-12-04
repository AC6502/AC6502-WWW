<script setup lang="ts">
import type { Build } from '~/utils/types'

defineProps<{ build: Build }>()
const { page } = useContent()
</script>

<template>
  <section id="assembly" class="bg-neutral-100 px-[5%] py-20">
    <div class="mx-auto flex max-w-[1280px] flex-wrap items-center gap-12">
      <div class="min-w-0 flex-[1_1_360px]">
        <h2 class="display text-[clamp(52px,9vw,72px)]">{{ page.assembly.title }}</h2>
        <p class="mt-3 text-neutral-700">{{ page.assembly.text }}</p>
        <div class="mt-6 flex flex-wrap gap-3">
          <a v-if="build.links.buildGuide" :href="build.links.buildGuide" class="btn">{{ page.assembly.buildGuide }}</a>
          <a v-if="build.links.boardFiles" :href="build.links.boardFiles" class="btn">{{ page.assembly.boardFiles }}</a>
        </div>
      </div>
      <div class="min-w-0 flex-[1_1_560px]">
        <PicturePlaceholder :picture="build.assembly.image" box-class="h-[420px] max-sm:h-[300px]" sizes="(min-width: 1100px) 760px, 90vw" />
      </div>
    </div>
  </section>
</template>
