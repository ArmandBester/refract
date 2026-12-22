import type { PosthocAnalysis, PosthocBracketSource } from "../api/client";

export const POSTHOC_ANALYSIS_LABELS: Record<PosthocAnalysis, string> = {
  "tukey-hsd": "Tukey HSD",
  "games-howell": "Games-Howell",
  "tamhane-t2": "Tamhane T2",
  "fisher-lsd": "Fisher LSD",
  "holm-sidak": "Holm-Sidak",
  "dunnett-t3": "Dunnett T3",
  "newman-keuls": "Newman-Keuls",
  dunnett: "Dunnett",
  "dunn-posthoc": "Dunn post-hoc",
  nemenyi: "Nemenyi",
};

export const POSTHOC_ANALYSES: PosthocAnalysis[] = [
  "tukey-hsd",
  "games-howell",
  "tamhane-t2",
  "fisher-lsd",
  "holm-sidak",
  "dunnett-t3",
  "newman-keuls",
  "dunnett",
  "dunn-posthoc",
  "nemenyi",
];

export function bracketSourceFor(analysis: PosthocAnalysis): PosthocBracketSource {
  const params: PosthocBracketSource["params"] = { alpha: 0.05 };
  if (analysis !== "dunn-posthoc" && analysis !== "nemenyi") {
    params.confidence_level = 0.95;
  }
  if (analysis === "dunnett") {
    params.control_group_index = 0;
  }
  if (analysis === "dunn-posthoc") {
    params.adjustment = "holm";
  }
  return { analysis, only_significant: true, params };
}
