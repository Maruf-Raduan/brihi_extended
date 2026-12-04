import type { Lang } from "./types";

/** Crop names as printed in the FRG-2024 Chapter 8 cropping patterns, in Bangla. */
const CROP_BN: Record<string, string> = {
  Boro: "বোরো",
  "T. Aman": "রোপা আমন",
  "B. Aman": "বোনা আমন",
  "T. Aus": "রোপা আউশ",
  "D. Aus": "বোনা আউশ",
  Fallow: "পতিত",
  Wheat: "গম",
  Maize: "ভুট্টা",
  Potato: "আলু",
  Mustard: "সরিষা",
  Lentil: "মসুর",
  Mungbean: "মুগ",
  Blackgram: "মাষকলাই",
  Grasspea: "খেসারি",
  Chickpea: "ছোলা",
  Cowpea: "ফেলন",
  Groundnut: "চীনাবাদাম",
  Soybean: "সয়াবিন",
  Sunflower: "সূর্যমুখী",
  Jute: "পাট",
  "Jute (O)": "তোষা পাট",
  Onion: "পেঁয়াজ",
  Garlic: "রসুন",
  Chilli: "মরিচ",
  Coriander: "ধনিয়া",
  Cabbage: "বাঁধাকপি",
  Okra: "ঢেঁড়স",
  "Sweet gourd": "মিষ্টি কুমড়া",
  Watermelon: "তরমুজ",
  Vegetables: "শাকসবজি",
};

/** "Boro - Fallow - T. Aman" -> "বোরো – পতিত – রোপা আমন" (unknown names are kept as printed). */
export function patternLabel(pattern: string, lang: Lang): string {
  return pattern
    .split(" - ")
    .map((c) => (lang === "bn" ? CROP_BN[c.trim()] ?? c.trim() : c.trim()))
    .join(" – ");
}
