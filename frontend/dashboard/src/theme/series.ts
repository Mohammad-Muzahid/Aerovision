// Categorical chart colours, in fixed order (slot 1 = first series). Stepped for the dark surface and checked
// with the dataviz palette validator against #101828: lightness, chroma, colour-blind separation and 3:1
// contrast all pass. A ninth series is never given a generated colour.
export const SERIES = ['#3987e5', '#d95926', '#199e70', '#c98500', '#d55181', '#008300', '#9085e9', '#e66767'] as const
