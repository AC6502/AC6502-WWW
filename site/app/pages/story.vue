<script setup lang="ts">
import type { Picture, StoryBlock } from '~/utils/types'

const { site, story, photos, links } = useContent()
const image = useImage()

// A block's picture: its own, or the gallery photo it names.
function pictureOf(block: StoryBlock): Picture | undefined {
  if (!block.photo) return block.picture
  const photo = photos.find((p) => p.id === block.photo)
  if (!photo) throw new Error(`data/story.json names a photo "${block.photo}" that isn't in data/gallery.json`)
  return photo.image
}

const buttons = story.end.buttons
  .map((b) => ({ label: b.label, href: b.href ?? links[b.link ?? ''] ?? '' }))
  .filter((b) => b.href)

const canonical = `${site.url}/story`
useSeoMeta({
  title: story.seo.title,
  description: story.seo.description,
  ogTitle: story.seo.title,
  ogDescription: story.seo.description,
  ogUrl: canonical,
  ogType: 'article',
  ogSiteName: site.name,
  ogImage: `${site.url}${image(story.preview).src}`,
  ogImageAlt: story.preview.alt,
  twitterCard: 'summary_large_image',
})
useHead({ link: [{ rel: 'canonical', href: canonical }] })
</script>

<template>
  <div class="font-sans text-[17px] leading-[1.55] text-neutral-950">
    <SiteHeader />
    <main class="px-[5%] pb-8">
      <article class="mx-auto max-w-[800px]">
        <header class="pt-16 pb-4">
          <p class="mb-2 text-sm font-semibold tracking-[0.14em] text-neutral-600 uppercase">{{ story.eyebrow }}</p>
          <h1 class="display text-[clamp(56px,9vw,94px)]">{{ story.title }}</h1>
          <p class="mt-5 text-xl text-neutral-700">{{ story.lede }}</p>
          <p class="mt-4 text-[15px] text-neutral-600">{{ story.byline }}</p>
        </header>

        <section v-for="section in story.sections" :id="section.id" :key="section.id" class="pt-14">
          <p class="mb-1 text-sm font-semibold text-neutral-600">{{ section.when }}</p>
          <h2 class="display mb-5 text-[clamp(40px,7vw,60px)]">{{ section.title }}</h2>
          <template v-for="(block, i) in section.blocks" :key="i">
            <p v-if="block.text" class="mb-5 text-lg leading-[1.65]">
              <StoryText :text="block.text" />
            </p>
            <div v-else-if="block.code" class="my-8 overflow-x-auto bg-neutral-950 px-6 py-6 sm:px-10">
              <pre role="img" :aria-label="block.label" class="font-mono text-[13px] leading-[1.25] text-green-400 sm:text-base sm:leading-[1.25]">{{ block.code.join('\n') }}</pre>
            </div>
            <figure
              v-else-if="pictureOf(block)"
              class="my-8"
              :class="pictureOf(block)!.height! > pictureOf(block)!.width! ? 'mx-auto max-w-[520px]' : ''"
            >
              <img
                v-bind="image(pictureOf(block)!)"
                sizes="(min-width: 890px) 800px, 90vw"
                loading="lazy"
                decoding="async"
                class="block h-auto w-full bg-neutral-950"
              />
              <figcaption class="mt-2.5 text-[15px] text-neutral-600"><StoryText :text="block.caption ?? ''" /></figcaption>
            </figure>
          </template>
        </section>
      </article>

      <section class="py-24 text-center">
        <h2 class="display mb-7 text-[clamp(56px,7vw,96px)]">{{ story.end.title }}</h2>
        <div class="flex flex-wrap justify-center gap-3">
          <a v-for="(b, i) in buttons" :key="b.label" :href="b.href" class="btn" :class="i === 0 ? 'btn-solid' : ''">{{ b.label }}</a>
        </div>
      </section>
    </main>
    <SiteFooter />
  </div>
</template>
