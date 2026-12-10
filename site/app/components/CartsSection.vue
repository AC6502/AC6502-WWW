<script setup lang="ts">
import type { Build } from '~/utils/types'

// Shown only for a build that takes carts. Play picks the game in the
// Emulation section's menu, when this build's menu can load it.
const props = defineProps<{ build: Build }>()
const emit = defineEmits<{ play: [id: string] }>()
const { page, carts, games } = useContent()

function playable(id: string) {
  if (!id || !props.build.emulation.emulator) return false
  const choice = props.build.emulation.software.find((c) => c.id === id)
  return !!choice && choice.params !== null
}
</script>

<template>
  <section v-if="build.carts" id="carts" class="bg-neutral-950 px-[5%] py-20 text-white">
    <div class="mx-auto max-w-[1280px]">
      <h2 class="display text-[clamp(52px,9vw,72px)]">{{ page.carts.title }}</h2>
      <p class="mt-2 mb-9 max-w-[680px] text-neutral-300">{{ build.carts }}</p>
      <div class="grid grid-cols-[repeat(auto-fit,minmax(260px,1fr))] gap-6">
        <figure v-for="board in carts.boards" :key="board.name" class="m-0">
          <PicturePlaceholder
            :picture="board.image"
            dark
            box-class="h-[220px]"
            img-class="block h-[220px] w-full object-contain"
            sizes="(min-width: 1100px) 410px, 90vw"
          />
          <figcaption class="mt-2.5 text-[15px] text-neutral-300">
            <span class="display block text-[28px] text-white">{{ board.name }}</span>{{ board.line }}
          </figcaption>
        </figure>
      </div>

      <h3 class="display mt-16 text-[44px]">{{ page.carts.gamesTitle }}</h3>
      <ul class="mt-5 grid grid-cols-[repeat(auto-fit,minmax(220px,1fr))] gap-5">
        <li v-for="game in games" :key="game.name" class="flex flex-col border border-neutral-700">
          <PicturePlaceholder :picture="game.art" dark box-class="aspect-[4/3]" img-class="block aspect-[4/3] w-full object-contain p-4" sizes="(min-width: 1100px) 300px, 90vw" />
          <div class="flex grow flex-col gap-2 p-4">
            <h4 class="display text-[30px]">{{ game.name }}</h4>
            <p class="text-[13px] tracking-[0.1em] text-neutral-400 uppercase">{{ game.kind }}</p>
            <p class="grow text-[15px] text-neutral-300">{{ game.line }}</p>
            <div class="flex flex-wrap gap-2">
              <a v-if="playable(game.software)" href="#emulate" class="btn btn-light btn-sm" @click="emit('play', game.software)">{{ page.carts.play }}</a>
              <a v-if="game.link.url" :href="game.link.url" class="btn btn-ghost btn-sm">{{ game.link.label }}</a>
            </div>
          </div>
        </li>
      </ul>
    </div>
  </section>
</template>
