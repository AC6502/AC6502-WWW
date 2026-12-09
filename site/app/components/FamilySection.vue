<script setup lang="ts">
import type { Build } from '~/utils/types'

const props = defineProps<{ build: Build }>()
const emit = defineEmits<{ choose: [id: string] }>()
const { page, builds } = useContent()
</script>

<template>
  <section id="family" class="px-[5%] py-20">
    <div class="mx-auto max-w-[1280px]">
    <h2 class="display text-[clamp(52px,9vw,72px)]">{{ page.family.title }}</h2>
    <p class="mt-2 mb-8 max-w-[620px] text-neutral-700">{{ page.family.intro }}</p>
    <ul class="grid grid-cols-2 gap-x-4 gap-y-6 sm:grid-cols-[repeat(auto-fit,minmax(200px,1fr))] sm:gap-5">
      <li v-for="b in builds" :key="b.id">
        <a
          :href="`/${b.id}`"
          class="group block no-underline"
          :aria-current="b.id === props.build.id ? 'true' : undefined"
          @click.prevent="emit('choose', b.id)"
        >
          <div class="aspect-[5/4] bg-neutral-950">
            <PicturePlaceholder
              :picture="b.photo"
              dark
              box-class="h-full"
              img-class="block h-full w-full object-contain"
              sizes="(min-width: 1100px) 240px, 50vw"
            />
          </div>
          <span
            class="display mt-2.5 block text-[28px] group-hover:underline sm:text-[34px]"
            :class="b.id === props.build.id ? 'underline decoration-2 underline-offset-4' : ''"
          >{{ b.name }}</span>
          <span class="block text-[15px] text-neutral-700">{{ b.line }}</span>
        </a>
      </li>
    </ul>
    </div>
  </section>
</template>
