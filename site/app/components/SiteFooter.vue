<script setup lang="ts">
const { site } = useContent()
const year = useRuntimeConfig().public.buildYear
</script>

<template>
  <footer class="bg-neutral-950 px-[5%] py-10 text-sm text-neutral-400">
    <div class="mx-auto flex max-w-[1280px] flex-wrap items-center justify-between gap-6">
      <span class="display text-[32px] text-white">{{ site.name }}</span>
      <span>{{ site.footer.credit }}</span>
      <span>{{ fill(site.footer.copyright, { year }) }}</span>
    </div>
  </footer>
</template>
