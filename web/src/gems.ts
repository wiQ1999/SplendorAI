export const GEMS = ['diamond', 'sapphire', 'emerald', 'ruby', 'onyx'] as const
export const TOKENS = [...GEMS, 'gold'] as const
export const GOLD = 5
export const MAX_TOKENS = 10

/** Letters used in move notation, in the same order as `TOKENS`. */
export const LETTERS = 'DSEROG'
