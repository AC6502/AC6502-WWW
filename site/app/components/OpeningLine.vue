<script setup lang="ts">
const { page } = useContent()
</script>

<template>
  <section id="top" class="px-[5%] pt-16 pb-8">
    <div class="mx-auto max-w-[1280px]">
    <p class="mb-2 text-sm font-semibold tracking-[0.14em] text-neutral-600 uppercase">{{ page.opening.eyebrow }}</p>
    <h1 class="display text-[clamp(64px,9vw,128px)]">{{ page.opening.title }}</h1>
    <p class="mt-5 max-w-[640px] text-xl text-neutral-700">{{ page.opening.lede }}</p>
    </div>
  </section>
</template>
