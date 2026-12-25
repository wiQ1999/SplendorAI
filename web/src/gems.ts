export const GEMS = ['diamond', 'sapphire', 'emerald', 'ruby', 'onyx'] as const
export const TOKENS = [...GEMS, 'gold'] as const
export const GOLD = 5
export const MAX_TOKENS = 10

/** Letters used in move notation, in the same order as `TOKENS`. */
export const LETTERS = 'DSEROG'

/** Every color has its own shape, so colors are never the only cue. */
export const SHAPES = [
  'M12 3 21 12 12 21 3 12Z',
  'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z',
  'M8 3h8l4 4v10l-4 4H8l-4-4V7Z',
  'M12 3l8 4.8v8.4L12 21l-8-4.8V7.8Z',
  'M5 5h14v14H5Z',
  'M12 2.5l2.8 6 6.5.8-4.8 4.5 1.3 6.5L12 17l-5.8 3.3 1.3-6.5L2.7 9.3l6.5-.8Z',
]
