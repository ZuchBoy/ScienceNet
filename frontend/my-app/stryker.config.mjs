/** @type {import('@stryker-mutator/api/core').PartialStrykerOptions} */
const config = {
  packageManager: "npm",
  reporters: ["clear-text", "progress"],
  testRunner: "vitest",
  coverageAnalysis: "all",
  mutate: [
    "models/**/*.ts",
    "controllers/**/*.ts",
    "!models/contentTypes.ts",
  ],
  vitest: {
    configFile: "vitest.config.mts",
  },
  thresholds: {
    high: 100,
    low: 100,
    break: 100,
  },
};

export default config;
