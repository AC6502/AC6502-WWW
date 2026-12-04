<script setup lang="ts">
import site from '../../data/site.json'

// One page for every address: `/` shows the home build, `/ace` and the rest
// their own. The same instance serves them all (key), so switching builds is
// a change of data, not a new page, and the reader stays where they are.
definePageMeta({
  key: 'landing',
  validate: (route) => {
    const id = route.params.build
    return !id || (typeof id === 'string' && site.order.includes(id))
  },
})

const route = useRoute()
const { byId } = useContent()
const image = useImage()

const isHome = computed(() => !route.params.build)
const build = computed(() => byId[(route.params.build as string) || site.home]!)

// One tour stop open, one program chosen, the emulator off: again for each build.
const stop = ref(0)
const choice = ref(0)
const powered = ref(false)
watch(
  () => build.value.id,
  () => {
    stop.value = 0
    choice.value = 0
    powered.value = false
  },
)

async function choose(id: string) {
  if (id === build.value.id) return
  await navigateTo(`/${id}`)
}

async function chooseFromFamily(id: string) {
  await choose(id)
  await nextTick()
  document.getElementById('build')?.scrollIntoView({ behavior: prefersReducedMotion() ? 'auto' : 'smooth' })
}

function play(id: string) {
  const index = build.value.emulation.software.findIndex((c) => c.id === id)
  if (index >= 0) choice.value = index
}

const title = computed(() =>
  isHome.value ? site.title : `${site.name} ${build.value.name}: ${build.value.line.replace(/\.$/, '')}`,
)
const description = computed(() => (isHome.value ? site.description : build.value.blurb))
const canonical = computed(() => `${site.url}${isHome.value ? '/' : `/${build.value.id}`}`)
const ogImage = computed(() => (build.value.photo.file ? `${site.url}${image(build.value.photo).src}` : undefined))

useSeoMeta({
  title,
  description,
  ogTitle: title,
  ogDescription: description,
  ogUrl: canonical,
  ogType: 'website',
  ogSiteName: site.name,
  ogImage,
  ogImageAlt: () => build.value.photo.alt,
  twitterCard: 'summary_large_image',
})
useHead({
  link: [{ rel: 'canonical', href: canonical }],
  // With no script, every tour stop is shown, one under another.
  noscript: [{ innerHTML: '<style>.tour-panel[hidden]{display:block!important;margin-bottom:2rem}</style>' }],
})
</script>

<template>
  <div class="font-sans text-[17px] leading-[1.55] text-neutral-950">
    <SiteHeader :build="build" />
    <main>
      <OpeningLine />
      <BuildMenu :build="build" @choose="choose" />
      <BuildHero :build="build" />
      <TourSection :build="build" :stop="stop" @choose="stop = $event" />
      <PortsSection :build="build" />
      <AssemblySection :build="build" />
      <EmulationSection
        :build="build"
        :choice="choice"
        :powered="powered"
        @choose="choice = $event"
        @power="powered = $event"
      />
      <CartsSection :build="build" @play="play" />
      <FamilySection :build="build" @choose="chooseFromFamily" />
      <StartBuilding />
    </main>
    <SiteFooter />
  </div>
</template>
