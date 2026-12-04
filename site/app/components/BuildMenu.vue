<script setup lang="ts">
import type { Build } from '~/utils/types'

// The segmented menu: a radio group whose radios are links, so it also works
// with no script (each build has its own prerendered address).
const props = defineProps<{ build: Build }>()
const emit = defineEmits<{ choose: [id: string] }>()
const { page, builds } = useContent()
const current = computed(() => builds.findIndex((b) => b.id === props.build.id))
</script>

<template>
  <div class="sticky top-0 z-20 border-y border-neutral-200 bg-white/95 px-[5%] py-3 backdrop-blur-sm">
    <div
      role="radiogroup"
      :aria-label="page.menu.label"
      data-roving
      class="mx-auto grid grid-cols-5 border-2 border-neutral-950 sm:flex sm:w-fit"
    >
      <a
        v-for="(b, i) in builds"
        :key="b.id"
        :href="`/${b.id}`"
        role="radio"
        :aria-checked="i === current ? 'true' : 'false'"
        :tabindex="i === current ? 0 : -1"
        data-roving-item
        class="flex min-h-[44px] items-center justify-center pt-0.5 font-display text-2xl tracking-[0.05em] no-underline focus-visible:outline-offset-[-6px] sm:min-w-[96px] sm:px-5"
        :class="i === current ? 'bg-neutral-950 text-white' : 'bg-white text-neutral-950 hover:bg-neutral-200'"
        @click.prevent="emit('choose', b.id)"
        @keydown="onRovingKey($event, builds.length, current, (n) => emit('choose', builds[n]!.id))"
      >{{ b.name }}</a>
    </div>
  </div>
</template>
