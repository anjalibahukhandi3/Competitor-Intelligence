const COLOURS = 8

/**
 * Each competitor keeps one colour in every chart.
 * index: the competitor's place in the full list
 */
export const companyColour = (index) => `var(--chart-${(index % COLOURS) + 1})`
