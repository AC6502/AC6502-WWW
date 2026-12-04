<script setup lang="ts">
import type { Picture } from '~/utils/types'

// A picture, or the striped box that stands in for one still to come.
const props = withDefaults(
  defineProps<{ picture: Picture; sizes?: string; dark?: boolean; boxClass?: string; imgClass?: string; eager?: boolean }>(),
  { sizes: '100vw', dark: false, boxClass: '', imgClass: 'block h-auto w-full', eager: false },
)
const image = useImage()
</script>

<template>
  <img
    v-if="props.picture.file"
    v-bind="image(props.picture)"
    :sizes="props.sizes"
    :class="props.imgClass"
    :loading="props.eager ? 'eager' : 'lazy'"
    :fetchpriority="props.eager ? 'high' : undefined"
    decoding="async"
  />
  <div v-else class="ph" :class="[props.dark ? 'ph-dark' : '', props.boxClass]">
    {{ props.picture.placeholder }}
  </div>
</template>
