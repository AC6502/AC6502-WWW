<script setup lang="ts">
// A line of the story, with its [label](address) links and *italics*.
defineProps<{ text: string }>()
</script>

<template>
  <template v-for="(piece, i) in pieces(text)" :key="i">
    <a v-if="piece.href" :href="piece.href" class="underline underline-offset-2 hover:text-neutral-500">{{ piece.text }}</a>
    <em v-else-if="piece.em">{{ piece.text }}</em>
    <template v-else>{{ piece.text }}</template>
  </template>
</template>
