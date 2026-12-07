import "i18next";
import type en from "./i18n/locales/en.json";
import type { UW_FORK_EN } from "./i18n/uwFork"; // Unusual Whales fork

declare module "i18next" {
  interface CustomTypeOptions {
    defaultNS: "translation";
    resources: {
      translation: typeof en & typeof UW_FORK_EN; // Unusual Whales fork
    };
  }
}
