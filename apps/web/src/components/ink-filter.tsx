/** SVG filter that gives stamps a real ink texture. Used with the `ink-texture` utility class. */
export function InkFilter() {
  return (
    <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden="true">
      <filter id="ink-texture" x="-10%" y="-10%" width="120%" height="120%">
        <feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves={2} seed={7} result="noise" />
        <feColorMatrix in="noise" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -1.25 1.38" result="mask" />
        <feComposite in="SourceGraphic" in2="mask" operator="in" result="speckled" />
        <feTurbulence type="fractalNoise" baseFrequency=".035" numOctaves={2} seed={3} result="warp" />
        <feDisplacementMap in="speckled" in2="warp" scale={3.5} xChannelSelector="R" yChannelSelector="G" />
      </filter>
    </svg>
  )
}
