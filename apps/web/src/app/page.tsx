import { Hero } from "@/components/landing/hero"
import { Flow } from "@/components/landing/flow"
import { Route, Micro, FinalCta } from "@/components/landing/scroll-scenes"
import { Header, RulesMarquee, Cost, Problem, Steps, Proof, Limits, Pricing, Footer } from "@/components/landing/sections"

export default function Home() {
  return (
    <>
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:bg-ic-ink focus:px-3 focus:py-2 focus:text-white">Aller au contenu</a>
      <Header />
      <main id="main">
        <Hero />
        <RulesMarquee />
        <Cost />
        <Problem />
        <Flow />
        <Route />
        <Steps />
        <Proof />
        <Micro />
        <Limits />
        <Pricing />
        <FinalCta />
      </main>
      <Footer />
    </>
  )
}
