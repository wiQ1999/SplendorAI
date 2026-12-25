/** Whether this device asks for no animations. */
export const prefersStillness = () => matchMedia('(prefers-reduced-motion: reduce)').matches
