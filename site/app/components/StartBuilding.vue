<script setup lang="ts">
const { page, links } = useContent()
const buttons = computed(() =>
  page.start.buttons.map((b) => ({ label: b.label, href: links[b.link] ?? '' })).filter((b) => b.href),
)
</script>

<template>
  <section id="start" class="px-[5%] py-24 text-center">
    <h2 class="display text-[clamp(56px,7vw,96px)]">{{ page.start.title }}</h2>
    <p class="mx-auto mt-3 mb-7 max-w-[560px] text-neutral-700">
      {{ page.start.lede }}<template v-if="links.discord"> {{ page.start.discord }}</template>
    </p>
    <div class="flex flex-wrap justify-center gap-3">
      <a v-for="(b, i) in buttons" :key="b.label" :href="b.href" class="btn" :class="i === 0 ? 'btn-solid' : ''">{{ b.label }}</a>
    </div>
  </section>
</template>
