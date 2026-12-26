<script setup lang="ts">
import type { Build } from '~/utils/types'

// With no build, on a page other than the landing page, the section links go to the landing page's.
const props = defineProps<{ build?: Build }>()
const { page, links } = useContent()

type NavItem = { label: string; href?: string; link?: string; needs?: string }
const home = (href?: string) => (href?.startsWith('#') && !props.build ? `/${href}` : href)
const items = computed(() =>
  (page.header.nav as NavItem[])
    .filter((item) => !(item.needs === 'carts' && props.build && !props.build.carts))
    .map((item) => ({ label: item.label, href: home(item.href) ?? links[item.link ?? ''] ?? '' }))
    .filter((item) => item.href),
)
</script>

<template>
  <header class="border-b border-neutral-200 px-[5%] py-[18px]">
    <div class="mx-auto flex max-w-[1280px] flex-wrap items-center justify-between gap-x-6 gap-y-3">
    <a :href="build ? '#top' : '/'" class="display text-[40px] no-underline">{{ page.header.home }}</a>
    <nav :aria-label="page.header.navLabel">
      <ul class="flex flex-wrap items-center gap-x-[22px] gap-y-2 text-[15px] font-medium">
        <li v-for="item in items" :key="item.label">
          <a :href="item.href" class="no-underline hover:text-neutral-600 hover:underline">{{ item.label }}</a>
        </li>
        <li v-if="links.discord">
          <a :href="links.discord" class="btn btn-sm">{{ page.header.discord }}</a>
        </li>
      </ul>
    </nav>
    </div>
  </header>
</template>
